"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { CallRecorder, type Recording } from "@/lib/callRecorder";
import {
  api,
  type EndReason,
  type QuestionMaterial,
  type RealtimeTokenResponse,
  type SessionEndRequest,
} from "@/lib/api";
import {
  appendText,
  emptyLine,
  patchLine,
  placeLine,
  removeLine,
  type Speaker,
  type TranscriptLine,
} from "@/lib/transcript";

export type { TranscriptLine } from "@/lib/transcript";

type Timing = { startedAtMs: number | null; endedAtMs: number | null };

type SaveState = "idle" | "saving" | "saved" | "error";

function toEndRequest(
  reason: EndReason,
  durationMs: number,
  lines: TranscriptLine[],
): SessionEndRequest {
  return {
    end_reason: reason,
    duration_ms: Math.max(0, durationMs),
    transcript: lines
      // Pending turns that never got text (noise, failed transcription) add nothing.
      .filter((l) => l.text.trim() !== "")
      .map((l) => ({
        id: l.id,
        role: l.role,
        text: l.text,
        interrupted: l.interrupted,
        started_at_ms: l.startedAtMs,
        ended_at_ms: l.endedAtMs,
      })),
  };
}

/** Must match TIME_UP_NOTICE in api/app/services/system_prompt.py. */
const TIME_UP_NOTICE = "TIME_UP: the interview time is almost over.";

type Status =
  | "idle"
  | "fetching-token"
  | "connecting"
  | "connected"
  | "ended"
  | "error";

export function useRealtimeSession(sessionId: string) {
  const [status, setStatus] = useState<Status>("idle");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [transcript, setTranscript] = useState<TranscriptLine[]>([]);
  const [tokenInfo, setTokenInfo] = useState<RealtimeTokenResponse | null>(
    null,
  );
  const [userSpeaking, setUserSpeaking] = useState(false);
  const [aiSpeaking, setAiSpeaking] = useState(false);
  // Mirrors of the speaking flags for code outside render (the video recorder).
  const aiSpeakingRef = useRef(false);
  const userSpeakingRef = useRef(false);
  const markAiSpeaking = useCallback((v: boolean) => {
    aiSpeakingRef.current = v;
    setAiSpeaking(v);
  }, []);
  const markUserSpeaking = useCallback((v: boolean) => {
    userSpeakingRef.current = v;
    setUserSpeaking(v);
  }, []);
  const [saveState, setSaveState] = useState<SaveState>("idle");
  const [muted, setMutedState] = useState(false);
  // What the interviewer is "screen sharing" (show_material tool): image and/or code.
  const [sharedMaterial, setSharedMaterial] = useState<QuestionMaterial | null>(null);
  // A tool result was sent; the interviewer continues once its response is done.
  const toolReplyPendingRef = useRef(false);
  // Timed interviews: the notice 1 minute before the end (see TIME_UP_NOTICE in the API).
  const timeUpTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Latest transcript for code that runs outside render (end, tab close).
  const transcriptRef = useRef<TranscriptLine[]>([]);
  // True once the call actually connected; only connected calls are saved.
  const connectedRef = useRef(false);
  // Guards against ending twice (Leave click + end_interview + tab close).
  const finishedRef = useRef(false);
  // Kept for "retry" if saving fails.
  const pendingSaveRef = useRef<SessionEndRequest | null>(null);

  const pcRef = useRef<RTCPeerConnection | null>(null);
  const dcRef = useRef<RTCDataChannel | null>(null);
  const audioElRef = useRef<HTMLAudioElement | null>(null);
  // Whole-call recording (both voices), browser-only.
  const callRecorderRef = useRef<CallRecorder | null>(null);
  const recordingUrlRef = useRef<string | null>(null);
  const mountedRef = useRef(true);
  const [recording, setRecording] = useState<Recording | null>(null);
  const [recordingVideo, setRecordingVideo] = useState(false);
  const localStreamRef = useRef<MediaStream | null>(null);

  // Clock for turn timing: ms since the data channel opened.
  const t0Ref = useRef<number>(0);
  // Speech timing can arrive before the item is placed in the transcript.
  const timingsRef = useRef<Map<string, Timing>>(new Map());
  // Interviewer item currently being spoken, for playback timing.
  const currentAssistantIdRef = useRef<string | null>(null);
  // Interviewer items whose audio actually started playing.
  const audioStartedRef = useRef<Set<string>>(new Set());
  // Interviewer items cancelled before any audio played; never shown.
  const droppedRef = useRef<Set<string>>(new Set());

  const now = useCallback(
    () => Math.round(performance.now() - t0Ref.current),
    [],
  );

  const setTiming = useCallback(
    (id: string, role: Speaker, patch: Partial<Timing>) => {
      const timing = {
        ...(timingsRef.current.get(id) ?? { startedAtMs: null, endedAtMs: null }),
        ...patch,
      };
      timingsRef.current.set(id, timing);
      // Only touch lines that already exist; placement picks timing up later.
      setTranscript((prev) =>
        prev.some((l) => l.id === id) ? patchLine(prev, id, role, patch) : prev,
      );
    },
    [],
  );

  const place = useCallback(
    (id: string, role: Speaker, previousId: string | null) => {
      const timing = timingsRef.current.get(id);
      setTranscript((prev) =>
        placeLine(prev, { ...emptyLine(id, role), ...timing }, previousId),
      );
    },
    [],
  );

  const cleanup = useCallback(() => {
    const callRecorder = callRecorderRef.current;
    callRecorderRef.current = null;
    void callRecorder?.stop().then((rec) => {
      if (!rec) return;
      // Unmounted meanwhile: nobody can play it, free it right away.
      if (!mountedRef.current) {
        URL.revokeObjectURL(rec.url);
        return;
      }
      recordingUrlRef.current = rec.url;
      setRecording(rec);
    });
    dcRef.current?.close();
    pcRef.current?.close();
    localStreamRef.current?.getTracks().forEach((t) => t.stop());
    if (audioElRef.current) {
      audioElRef.current.srcObject = null;
    }
    dcRef.current = null;
    pcRef.current = null;
    localStreamRef.current = null;
    markUserSpeaking(false);
    markAiSpeaking(false);
    setRecordingVideo(false);
    setSharedMaterial(null);
    toolReplyPendingRef.current = false;
    if (timeUpTimerRef.current) clearTimeout(timeUpTimerRef.current);
    timeUpTimerRef.current = null;
  }, [markAiSpeaking, markUserSpeaking]);

  useEffect(() => {
    transcriptRef.current = transcript;
  }, [transcript]);

  const save = useCallback(
    (body: SessionEndRequest, keepalive = false) => {
      setSaveState("saving");
      api
        .endSession(sessionId, body, { keepalive })
        .then(() => {
          pendingSaveRef.current = null;
          setSaveState("saved");
        })
        .catch((err) => {
          console.error("Saving interview failed:", err);
          setSaveState("error");
        });
    },
    [sessionId],
  );

  const finish = useCallback(
    (reason: EndReason, keepalive = false) => {
      if (finishedRef.current) return;
      finishedRef.current = true;
      const durationMs = connectedRef.current ? now() : 0;
      cleanup();
      setStatus("ended");
      if (!connectedRef.current) return;

      const body = toEndRequest(reason, durationMs, transcriptRef.current);
      pendingSaveRef.current = body;
      save(body, keepalive);
    },
    [cleanup, now, save],
  );

  const end = useCallback(() => finish("user_left"), [finish]);

  const retrySave = useCallback(() => {
    if (pendingSaveRef.current) save(pendingSaveRef.current);
  }, [save]);

  /** Mute = stop sending mic audio (the track stays open, so unmute is instant). */
  const setMuted = useCallback((next: boolean) => {
    localStreamRef.current?.getAudioTracks().forEach((t) => (t.enabled = !next));
    setMutedState(next);
  }, []);

  const start = useCallback(async (options: {
    micDeviceId?: string | null;
    /** Also record the call as a video (interviewer tile + your camera). */
    video?: { interviewerName: string; getCameraStream: () => MediaStream | null } | null;
  } = {}) => {
    try {
      setStatus("fetching-token");
      setErrorMsg(null);
      setTranscript([]);
      timingsRef.current.clear();
      audioStartedRef.current.clear();
      if (recordingUrlRef.current) URL.revokeObjectURL(recordingUrlRef.current);
      recordingUrlRef.current = null;
      setRecording(null);
      droppedRef.current.clear();
      currentAssistantIdRef.current = null;
      connectedRef.current = false;
      finishedRef.current = false;
      pendingSaveRef.current = null;
      setSaveState("idle");
      const token = await api.realtimeToken(sessionId);
      setTokenInfo(token);
      setStatus("connecting");

      const pc = new RTCPeerConnection();
      pcRef.current = pc;

      const audioEl = new Audio();
      audioEl.autoplay = true;
      audioElRef.current = audioEl;
      const callRecorder = CallRecorder.create(
        options.video
          ? {
              interviewerName: options.video.interviewerName,
              getCameraStream: options.video.getCameraStream,
              isInterviewerSpeaking: () => aiSpeakingRef.current,
              isUserSpeaking: () => userSpeakingRef.current,
            }
          : null,
      );
      callRecorderRef.current = callRecorder;
      pc.ontrack = (event) => {
        audioEl.srcObject = event.streams[0];
        callRecorder?.addStream(event.streams[0]);
      };

      const mediaStream = await navigator.mediaDevices.getUserMedia({
        audio: {
          ...(options.micDeviceId ? { deviceId: { exact: options.micDeviceId } } : {}),
          // Ask the browser for its clean-up explicitly: speakers echoing the
          // interviewer and room noise would otherwise interrupt them.
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      mediaStream.getAudioTracks().forEach((t) => (t.enabled = true));
      setMutedState(false);
      localStreamRef.current = mediaStream;
      callRecorder?.addStream(mediaStream);
      mediaStream.getTracks().forEach((t) => pc.addTrack(t, mediaStream));

      const dc = pc.createDataChannel("oai-events");
      dcRef.current = dc;

      dc.addEventListener("open", () => {
        t0Ref.current = performance.now();
        connectedRef.current = true;
        callRecorder?.start();
        setRecordingVideo(callRecorder?.kind === "video");
        setStatus("connected");
        // The interviewer opens the call, like a real interview.
        dc.send(JSON.stringify({ type: "response.create" }));

        // From length - 1 minute on: no new questions (the interviewer finishes
        // the current one and closes). Running over is fine.
        if (token.duration_minutes) {
          timeUpTimerRef.current = setTimeout(() => {
            if (dc.readyState !== "open") return;
            dc.send(
              JSON.stringify({
                type: "conversation.item.create",
                item: {
                  type: "message",
                  role: "system",
                  content: [{ type: "input_text", text: TIME_UP_NOTICE }],
                },
              }),
            );
          }, (token.duration_minutes - 1) * 60_000);
        }
      });

      // Azure closes the session (network loss, or its 30-minute limit): end and
      // save what we have instead of leaving a silent call open.
      dc.addEventListener("close", () => finish("connection_lost"));
      pc.addEventListener("connectionstatechange", () => {
        if (pc.connectionState === "failed") finish("connection_lost");
      });

      dc.addEventListener("message", (ev) => {
        try {
          const msg = JSON.parse(ev.data);

          if (
            process.env.NODE_ENV !== "production" &&
            !String(msg.type).endsWith(".delta")
          ) {
            console.debug("[realtime]", msg.type, msg);
          }

          switch (msg.type) {
            // Speaking indicators + candidate turn timing. Over WebRTC, audio
            // travels on the media track, so we rely on server events.
            case "input_audio_buffer.speech_started":
              markUserSpeaking(true);
              setTiming(msg.item_id, "user", { startedAtMs: now() });
              break;
            case "input_audio_buffer.speech_stopped":
              markUserSpeaking(false);
              setTiming(msg.item_id, "user", { endedAtMs: now() });
              break;
            case "output_audio_buffer.started":
              markAiSpeaking(true);
              if (currentAssistantIdRef.current) {
                audioStartedRef.current.add(currentAssistantIdRef.current);
                setTiming(currentAssistantIdRef.current, "assistant", {
                  startedAtMs: now(),
                });
              }
              break;
            case "output_audio_buffer.stopped":
              markAiSpeaking(false);
              if (currentAssistantIdRef.current) {
                setTiming(currentAssistantIdRef.current, "assistant", {
                  endedAtMs: now(),
                });
              }
              break;
            // Playback cut short because the candidate started talking.
            case "output_audio_buffer.cleared": {
              markAiSpeaking(false);
              const id = currentAssistantIdRef.current;
              if (id && audioStartedRef.current.has(id)) {
                setTiming(id, "assistant", { endedAtMs: now() });
                setTranscript((prev) =>
                  patchLine(prev, id, "assistant", { interrupted: true }),
                );
              }
              break;
            }
            // A cancelled response may never have been heard. Its text arrives
            // faster than its audio, so drop replies with no audio played.
            case "response.done": {
              const response = msg.response as {
                status?: string;
                output?: { id: string; type: string }[];
              };
              if (toolReplyPendingRef.current) {
                toolReplyPendingRef.current = false;
                // Only continue if the interviewer stopped to wait for the tool.
                // If it already spoke in this response, another one would repeat
                // the question; if interrupted, the candidate's speech continues.
                const spoke = (response?.output ?? []).some((item) => item.type === "message");
                if (response?.status !== "cancelled" && !spoke) {
                  dc.send(JSON.stringify({ type: "response.create" }));
                }
              }
              if (response?.status !== "cancelled") break;
              for (const item of response.output ?? []) {
                if (item.type !== "message") continue;
                if (audioStartedRef.current.has(item.id)) {
                  setTranscript((prev) =>
                    patchLine(prev, item.id, "assistant", { interrupted: true }),
                  );
                } else {
                  droppedRef.current.add(item.id);
                  setTranscript((prev) => removeLine(prev, item.id));
                }
              }
              break;
            }

            // Ordering: the server announces every item with the id of the
            // item before it, before any (slow) transcription arrives.
            case "input_audio_buffer.committed":
              place(msg.item_id, "user", msg.previous_item_id ?? null);
              break;
            case "conversation.item.added":
            case "conversation.item.created": {
              const item = msg.item as { id: string; type: string; role?: string };
              if (
                item?.type === "message" &&
                (item.role === "user" || item.role === "assistant")
              ) {
                if (droppedRef.current.has(item.id)) break;
                if (item.role === "assistant") {
                  currentAssistantIdRef.current = item.id;
                }
                place(item.id, item.role, msg.previous_item_id ?? null);
              }
              break;
            }

            // Interviewer text
            case "response.output_audio_transcript.delta":
              if (droppedRef.current.has(msg.item_id)) break;
              setTranscript((prev) =>
                appendText(prev, msg.item_id, "assistant", msg.delta ?? ""),
              );
              break;
            case "response.output_audio_transcript.done":
              if (droppedRef.current.has(msg.item_id)) break;
              setTranscript((prev) =>
                patchLine(prev, msg.item_id, "assistant", {
                  text: msg.transcript ?? "",
                  done: true,
                }),
              );
              break;

            // Candidate text: stream it in as soon as transcription starts,
            // then replace it with the final transcript.
            case "conversation.item.input_audio_transcription.delta":
              setTranscript((prev) => {
                const line = prev.find((l) => l.id === msg.item_id);
                if (line?.done) return prev;
                return appendText(prev, msg.item_id, "user", msg.delta ?? "");
              });
              break;
            case "conversation.item.input_audio_transcription.completed":
              setTranscript((prev) =>
                patchLine(prev, msg.item_id, "user", {
                  text: msg.transcript ?? "",
                  done: true,
                }),
              );
              break;
            case "conversation.item.input_audio_transcription.failed":
              console.error("User transcription failed:", msg);
              setTranscript((prev) =>
                patchLine(prev, msg.item_id, "user", { done: true }),
              );
              setErrorMsg(
                `Could not transcribe your answer: ${
                  (msg.error as { message?: string })?.message ?? "unknown"
                }`,
              );
              break;

            // AI called end_interview tool → end the session
            case "response.function_call_arguments.done":
              if (msg.name === "end_interview") {
                // Small delay so the "Thanks for your time" audio finishes.
                setTimeout(() => finish("completed"), 1500);
              } else if (msg.name === "show_material" || msg.name === "hide_material") {
                let output: { shown: boolean; note?: string };
                if (msg.name === "hide_material") {
                  setSharedMaterial(null);
                  output = { shown: false };
                } else {
                  let position: unknown;
                  try {
                    position = JSON.parse(msg.arguments ?? "{}").position;
                  } catch {
                    position = undefined;
                  }
                  const material = token.question_materials[String(position)];
                  if (material) setSharedMaterial(material);
                  output = material
                    ? { shown: true }
                    : { shown: false, note: "This question has no image or code to show." };
                }
                // Answer the tool call; the interviewer continues after response.done.
                dc.send(
                  JSON.stringify({
                    type: "conversation.item.create",
                    item: {
                      type: "function_call_output",
                      call_id: msg.call_id,
                      output: JSON.stringify(output),
                    },
                  }),
                );
                toolReplyPendingRef.current = true;
              }
              break;

            case "error":
              console.error("Realtime error event:", msg);
              setErrorMsg(
                `Realtime API error: ${
                  (msg.error as { message?: string })?.message ?? "unknown"
                }`,
              );
              break;
          }
        } catch {
          // ignore non-JSON frames
        }
      });

      const offer = await pc.createOffer();
      await pc.setLocalDescription(offer);

      const sdpResponse = await fetch(
        `${token.webrtc_url}?model=${encodeURIComponent(token.deployment)}`,
        {
          method: "POST",
          body: offer.sdp,
          headers: {
            Authorization: `Bearer ${token.client_secret}`,
            "Content-Type": "application/sdp",
          },
        },
      );

      if (!sdpResponse.ok) {
        const text = await sdpResponse.text();
        throw new Error(`WebRTC handshake failed: ${sdpResponse.status} ${text}`);
      }

      const answerSdp = await sdpResponse.text();
      await pc.setRemoteDescription({ type: "answer", sdp: answerSdp });
    } catch (err) {
      console.error("Realtime session failed:", err);
      setErrorMsg(err instanceof Error ? err.message : String(err));
      setStatus("error");
      cleanup();
    }
  }, [sessionId, now, setTiming, place, cleanup, finish, markAiSpeaking, markUserSpeaking]);

  // Closing the tab or navigating away mid-call still saves the interview.
  // Only for calls that connected: React Strict Mode unmounts once in dev.
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      if (recordingUrlRef.current) URL.revokeObjectURL(recordingUrlRef.current);
    };
  }, []);

  useEffect(() => {
    const leaveIfLive = () => {
      if (connectedRef.current) finish("user_left", true);
      else cleanup();
    };
    window.addEventListener("pagehide", leaveIfLive);
    return () => {
      window.removeEventListener("pagehide", leaveIfLive);
      leaveIfLive();
    };
  }, [finish, cleanup]);

  return {
    status,
    errorMsg,
    transcript,
    tokenInfo,
    userSpeaking,
    aiSpeaking,
    saveState,
    muted,
    setMuted,
    /** Image and/or code the interviewer is showing, like a shared screen; null when none. */
    sharedMaterial,
    /** Local recording of the call (audio, or video if requested); null until it ends. */
    recording,
    /** True while a video of the call is being recorded (for the REC mark). */
    recordingVideo,
    start,
    end,
    retrySave,
  };
}