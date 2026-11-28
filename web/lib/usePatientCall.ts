"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { CallRecorder, type Recording } from "@/lib/callRecorder";
import type { Expression } from "@/lib/avatar";
import { api, ApiError, type CallEndRequest, type EndReason, type Finding, type RealtimeTokenResponse } from "@/lib/api";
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
): CallEndRequest {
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

/** The patient prompt (api/app/services/patient_prompt.py) reacts to messages starting with TIME_UP. */
const TIME_UP_NOTICE = "TIME_UP: the consultation time is almost over.";

type Status =
  | "idle"
  | "fetching-token"
  | "connecting"
  | "connected"
  | "ended"
  | "error";

/** A voice call with a patient over WebRTC; the transcript is saved when it ends. */
export function usePatientCall(sessionId: string, opts: { bodyLanguage?: boolean } = {}) {
  // 3D avatar: ask for mood, gesture and face per patient answer (see api.bodyLanguage).
  const bodyLanguageRef = useRef(false);
  const wantBodyLanguage = Boolean(opts.bodyLanguage);
  useEffect(() => {
    bodyLanguageRef.current = wantBodyLanguage;
  }, [wantBodyLanguage]);
  const lastDoctorRef = useRef("");
  const patientTextRef = useRef(new Map<string, string>());
  const askedRef = useRef(new Set<string>());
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
  // Optional recording of the call, made in this browser only.
  const callRecorderRef = useRef<CallRecorder | null>(null);
  const recordingUrlRef = useRef<string | null>(null);
  const mountedRef = useRef(true);
  const [recording, setRecording] = useState<Recording | null>(null);
  const [recordingVideo, setRecordingVideo] = useState(false);
  const [saveState, setSaveState] = useState<SaveState>("idle");
  const [muted, setMutedState] = useState(false);
  // What the patient is showing right now (show_finding), and everything shown in this call.
  const [finding, setFindingState] = useState<Finding | null>(null);
  const findingRef = useRef<Finding | null>(null);
  const setFinding = useCallback((f: Finding | null) => {
    findingRef.current = f;
    setFindingState(f);
  }, []);
  const [shown, setShown] = useState<Finding[]>([]);
  // A tool result was sent; the patient continues once that response is done.
  const toolReplyPendingRef = useRef(false);
  // The patient walked out (end_consultation).
  const [patientLeft, setPatientLeft] = useState(false);
  // The patient's voice (for the 3D avatar's lip sync) and its body language (express tool).
  const [remoteStream, setRemoteStream] = useState<MediaStream | null>(null);
  const [expression, setExpression] = useState<Expression | null>(null);
  // The notice 1 minute before the end (see TIME_UP_NOTICE).
  const timeUpTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Latest transcript for code that runs outside render (end, tab close).
  const transcriptRef = useRef<TranscriptLine[]>([]);
  // True once the call actually connected; only connected calls are saved.
  const connectedRef = useRef(false);
  // Guards against ending twice (Leave click + tab close).
  const finishedRef = useRef(false);
  // Kept for "retry" if saving fails.
  const pendingSaveRef = useRef<CallEndRequest | null>(null);

  const pcRef = useRef<RTCPeerConnection | null>(null);
  const dcRef = useRef<RTCDataChannel | null>(null);
  const audioElRef = useRef<HTMLAudioElement | null>(null);
  const localStreamRef = useRef<MediaStream | null>(null);

  // Clock for turn timing: ms since the data channel opened.
  const t0Ref = useRef<number>(0);
  // Speech timing can arrive before the item is placed in the transcript.
  const timingsRef = useRef<Map<string, Timing>>(new Map());
  // Patient item currently being spoken, for playback timing.
  const currentAssistantIdRef = useRef<string | null>(null);
  // Patient items whose audio actually started playing.
  const audioStartedRef = useRef<Set<string>>(new Set());
  // Patient items cancelled before any audio played; never shown.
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
    setRecordingVideo(false);
    setFinding(null);
    toolReplyPendingRef.current = false;
    dcRef.current?.close();
    pcRef.current?.close();
    localStreamRef.current?.getTracks().forEach((t) => t.stop());
    setRemoteStream(null);
    if (audioElRef.current) {
      audioElRef.current.srcObject = null;
    }
    dcRef.current = null;
    pcRef.current = null;
    localStreamRef.current = null;
    markUserSpeaking(false);
    markAiSpeaking(false);
    if (timeUpTimerRef.current) clearTimeout(timeUpTimerRef.current);
    timeUpTimerRef.current = null;
  }, [markAiSpeaking, markUserSpeaking, setFinding]);

  useEffect(() => {
    transcriptRef.current = transcript;
  }, [transcript]);

  const save = useCallback(
    (body: CallEndRequest, keepalive = false) => {
      setSaveState("saving");
      api
        .endPatientCall(sessionId, body, { keepalive })
        .then(() => {
          pendingSaveRef.current = null;
          setSaveState("saved");
        })
        .catch((err) => {
          console.error("Saving the conversation failed:", err);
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

  /** Once per patient answer: mood, gesture and face for the avatar; a failure just keeps the last one. */
  const askBodyLanguage = useCallback(
    (itemId: string, patient: string) => {
      if (askedRef.current.has(itemId)) return;
      askedRef.current.add(itemId);
      api
        .bodyLanguage(sessionId, { doctor: lastDoctorRef.current.slice(-2000), patient: patient.slice(0, 2000) })
        .then((r) => setExpression({ ...r, at: Date.now() }))
        .catch(() => undefined);
    },
    [sessionId],
  );

  const start = useCallback(async (options: {
    micDeviceId?: string | null;
    /** Record the call: audio only, or also as a video (patient tile + your camera). Null = no recording. */
    record?: { video: boolean; patientName: string; portrait: string | null; getCameraStream: () => MediaStream | null } | null;
  } = {}) => {
    try {
      setStatus("fetching-token");
      setErrorMsg(null);
      setTranscript([]);
      setExpression(null);
      patientTextRef.current.clear();
      askedRef.current.clear();
      lastDoctorRef.current = "";
      timingsRef.current.clear();
      audioStartedRef.current.clear();
      droppedRef.current.clear();
      setShown([]);
      setPatientLeft(false);
      if (recordingUrlRef.current) URL.revokeObjectURL(recordingUrlRef.current);
      recordingUrlRef.current = null;
      setRecording(null);
      currentAssistantIdRef.current = null;
      connectedRef.current = false;
      finishedRef.current = false;
      pendingSaveRef.current = null;
      setSaveState("idle");
      const token = await api.patientRealtimeToken(sessionId);
      setTokenInfo(token);
      setStatus("connecting");

      const pc = new RTCPeerConnection();
      pcRef.current = pc;

      const audioEl = new Audio();
      audioEl.autoplay = true;
      audioElRef.current = audioEl;
      const rec = options.record;
      const callRecorder = rec
        ? CallRecorder.create(
            rec.video
              ? {
                  patientName: rec.patientName,
                  portrait: rec.portrait,
                  getCameraStream: rec.getCameraStream,
                  isPatientSpeaking: () => aiSpeakingRef.current,
                  getShownImage: () =>
                    findingRef.current?.kind === "image" ? { url: findingRef.current.url, title: findingRef.current.title } : null,
                  isUserSpeaking: () => userSpeakingRef.current,
                }
              : null,
          )
        : null;
      callRecorderRef.current = callRecorder;
      pc.ontrack = (event) => {
        audioEl.srcObject = event.streams[0];
        setRemoteStream(event.streams[0]);
        callRecorder?.addStream(event.streams[0]);
      };

      const mediaStream = await navigator.mediaDevices.getUserMedia({
        audio: {
          ...(options.micDeviceId ? { deviceId: { exact: options.micDeviceId } } : {}),
          // Ask the browser for its clean-up explicitly: speakers echoing the
          // patient and room noise would otherwise interrupt them.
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
        // The patient speaks first (their opening line, or a short greeting).
        dc.send(JSON.stringify({ type: "response.create" }));

        // One minute before the end: the patient brings up nothing new. Running over is fine.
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

      // OpenAI closes the session (network loss, or its 30-minute limit): end and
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
            // Speaking indicators + student turn timing. Over WebRTC, audio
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
            // Playback cut short because the student started talking.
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
                // Continue only if the patient stopped to wait for the tool; if it already spoke in
                // this response, another one would repeat itself; if cancelled, the student is talking.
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

            // Patient text
            case "response.output_audio_transcript.delta":
              if (droppedRef.current.has(msg.item_id)) break;
              if (bodyLanguageRef.current && msg.item_id) {
                const text = (patientTextRef.current.get(msg.item_id) ?? "") + (msg.delta ?? "");
                patientTextRef.current.set(msg.item_id, text);
                // The first sentence or so is enough; the voice plays well behind the text.
                if (text.length >= 60) askBodyLanguage(msg.item_id, text);
              }
              setTranscript((prev) =>
                appendText(prev, msg.item_id, "assistant", msg.delta ?? ""),
              );
              break;
            case "response.output_audio_transcript.done":
              if (droppedRef.current.has(msg.item_id)) break;
              if (bodyLanguageRef.current && msg.item_id && msg.transcript) askBodyLanguage(msg.item_id, msg.transcript);
              setTranscript((prev) =>
                patchLine(prev, msg.item_id, "assistant", {
                  text: msg.transcript ?? "",
                  done: true,
                }),
              );
              break;

            // Student text: stream it in as soon as transcription starts,
            // then replace it with the final transcript.
            case "conversation.item.input_audio_transcription.delta":
              setTranscript((prev) => {
                const line = prev.find((l) => l.id === msg.item_id);
                if (line?.done) return prev;
                return appendText(prev, msg.item_id, "user", msg.delta ?? "");
              });
              break;
            case "conversation.item.input_audio_transcription.completed":
              if (msg.transcript) lastDoctorRef.current = msg.transcript;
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

            // The patient shows an examination finding, or leaves.
            case "response.function_call_arguments.done": {
              let output: Record<string, unknown> = { ok: true };
              if (msg.name === "show_finding") {
                let id: unknown;
                try {
                  id = JSON.parse(msg.arguments ?? "{}").finding_id;
                } catch {
                  id = undefined;
                }
                const found = typeof id === "string" ? token.findings?.[id] : undefined;
                if (found) {
                  setFinding(found);
                  setShown((prev) => (prev.some((f) => f.url === found.url) ? prev : [...prev, found]));
                  output = { shown: true, note: "The doctor can see or hear it now. Do not describe it medically." };
                } else {
                  output = { shown: false, note: "There is no such finding. Show nothing and describe nothing." };
                }
              } else if (msg.name === "end_consultation") {
                setPatientLeft(true);
                // Let the goodbye be heard, then hang up.
                setTimeout(() => finish("patient_left"), 2500);
                break;
              }
              dc.send(
                JSON.stringify({
                  type: "conversation.item.create",
                  item: { type: "function_call_output", call_id: msg.call_id, output: JSON.stringify(output) },
                }),
              );
              toolReplyPendingRef.current = true;
              break;
            }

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
      const detail = err instanceof ApiError ? (err.body as { detail?: unknown })?.detail : null;
      setErrorMsg(typeof detail === "string" ? detail : err instanceof Error ? err.message : String(err));
      setStatus("error");
      cleanup();
    }
  }, [sessionId, now, setTiming, place, cleanup, finish, markAiSpeaking, markUserSpeaking, setFinding, askBodyLanguage]);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      if (recordingUrlRef.current) URL.revokeObjectURL(recordingUrlRef.current);
    };
  }, []);

  // Closing the tab or navigating away mid-call still saves the conversation.
  // Only for calls that connected: React Strict Mode unmounts once in dev.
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
    start,
    end,
    retrySave,
    /** Recording of the call made in this browser (if asked for); null until the call ends. */
    recording,
    /** True while a video of the call is being recorded (for the REC mark). */
    recordingVideo,
    /** The examination image or sound the patient is showing now; null when none. */
    finding,
    /** Close the shown finding (the student is done looking or listening). */
    closeFinding: () => setFinding(null),
    /** Everything the patient showed in this call, in order. */
    shown,
    /** The patient left the consultation because of the student's behaviour. */
    patientLeft,
    /** The patient's voice, for the 3D avatar's lip sync. */
    remoteStream,
    /** Last body language the patient chose (express tool). */
    expression,
  };
}