"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";

/**
 * Speech-to-text for a single answer, via a transcription-only Realtime
 * session (no AI voice). The server splits speech into segments at pauses;
 * each segment streams text (interim) and then a final transcript.
 */

type Status = "idle" | "connecting" | "listening" | "finishing" | "error";

// How long Stop waits for the last segment's transcript before closing.
const FINISH_TIMEOUT_MS = 4_000;

export function useDictation({
  roleId,
  projectId,
  onFinal,
  onFinished,
  record = false,
}: {
  /** Gives the transcriber the role's vocabulary; null when recording notes before a role is picked. */
  roleId: string | null;
  projectId: string | null;
  /** Called with each finished segment, in the order it was spoken. */
  onFinal: (text: string) => void;
  /** Called once after Stop, when every segment has been delivered. */
  onFinished?: () => void;
  /** Also record the audio locally for playback. Never uploaded. */
  record?: boolean;
}) {
  const [status, setStatus] = useState<Status>("idle");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [interim, setInterim] = useState("");
  const [recordingUrl, setRecordingUrl] = useState<string | null>(null);
  const [listenedMs, setListenedMs] = useState<number | null>(null);

  const recorderRef = useRef<MediaRecorder | null>(null);
  const recordingUrlRef = useRef<string | null>(null);
  const listenStartRef = useRef<number | null>(null);

  const pcRef = useRef<RTCPeerConnection | null>(null);
  const dcRef = useRef<RTCDataChannel | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const finishTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  // After Stop: true until the server confirms the final commit (or that it was empty).
  const awaitingFinalCommitRef = useRef(false);

  // Segments in spoken order; transcripts can complete out of order.
  const orderRef = useRef<string[]>([]);
  const finalTextRef = useRef<Map<string, string>>(new Map());
  const interimRef = useRef<Map<string, string>>(new Map());

  const onFinalRef = useRef(onFinal);
  const onFinishedRef = useRef(onFinished);
  useEffect(() => {
    onFinalRef.current = onFinal;
    onFinishedRef.current = onFinished;
  }, [onFinal, onFinished]);

  const stopRecorder = useCallback(() => {
    if (recorderRef.current?.state === "recording") recorderRef.current.stop();
    recorderRef.current = null;
  }, []);

  const clearRecording = useCallback(() => {
    if (recordingUrlRef.current) URL.revokeObjectURL(recordingUrlRef.current);
    recordingUrlRef.current = null;
    setRecordingUrl(null);
  }, []);

  const close = useCallback(() => {
    if (finishTimerRef.current) clearTimeout(finishTimerRef.current);
    finishTimerRef.current = null;
    stopRecorder();
    dcRef.current?.close();
    pcRef.current?.close();
    streamRef.current?.getTracks().forEach((t) => t.stop());
    dcRef.current = null;
    pcRef.current = null;
    streamRef.current = null;
  }, [stopRecorder]);

  const renderInterim = useCallback(() => {
    setInterim(
      orderRef.current
        .map((id) => interimRef.current.get(id) ?? "")
        .filter(Boolean)
        .join(" "),
    );
  }, []);

  /** Emit finished segments from the front of the queue, keeping spoken order. */
  const flush = useCallback(() => {
    while (orderRef.current.length > 0) {
      const id = orderRef.current[0];
      const text = finalTextRef.current.get(id);
      if (text === undefined) break;
      orderRef.current.shift();
      finalTextRef.current.delete(id);
      interimRef.current.delete(id);
      if (text.trim()) onFinalRef.current(text.trim());
    }
    renderInterim();
  }, [renderInterim]);

  const finishIfDrained = useCallback(() => {
    if (
      dcRef.current &&
      !awaitingFinalCommitRef.current &&
      orderRef.current.length === 0
    ) {
      close();
      setStatus("idle");
      onFinishedRef.current?.();
    }
  }, [close]);

  const start = useCallback(async () => {
    try {
      setErrorMsg(null);
      setInterim("");
      setListenedMs(null);
      clearRecording();
      orderRef.current = [];
      awaitingFinalCommitRef.current = false;
      finalTextRef.current.clear();
      interimRef.current.clear();
      setStatus("connecting");

      const token = await api.transcriptionToken(roleId, projectId);

      const pc = new RTCPeerConnection();
      pcRef.current = pc;
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      stream.getTracks().forEach((t) => pc.addTrack(t, stream));

      const dc = pc.createDataChannel("oai-events");
      dcRef.current = dc;
      dc.addEventListener("open", () => {
        listenStartRef.current = performance.now();
        if (record && typeof MediaRecorder !== "undefined") {
          const recorder = new MediaRecorder(stream);
          const chunks: Blob[] = [];
          recorder.ondataavailable = (e) => {
            if (e.data.size > 0) chunks.push(e.data);
          };
          recorder.onstop = () => {
            if (chunks.length === 0) return;
            const url = URL.createObjectURL(
              new Blob(chunks, { type: recorder.mimeType }),
            );
            recordingUrlRef.current = url;
            setRecordingUrl(url);
          };
          recorder.start();
          recorderRef.current = recorder;
        }
        setStatus("listening");
      });
      dc.addEventListener("message", (ev) => {
        let msg;
        try {
          msg = JSON.parse(ev.data);
        } catch {
          return; // ignore non-JSON frames
        }
        switch (msg.type) {
          case "input_audio_buffer.committed":
            if (!orderRef.current.includes(msg.item_id)) {
              orderRef.current.push(msg.item_id);
            }
            awaitingFinalCommitRef.current = false;
            break;
          case "conversation.item.input_audio_transcription.delta":
            interimRef.current.set(
              msg.item_id,
              (interimRef.current.get(msg.item_id) ?? "") + (msg.delta ?? ""),
            );
            renderInterim();
            break;
          case "conversation.item.input_audio_transcription.completed":
            finalTextRef.current.set(msg.item_id, msg.transcript ?? "");
            flush();
            if (finishTimerRef.current) finishIfDrained();
            break;
          case "conversation.item.input_audio_transcription.failed":
            console.error("Dictation segment failed:", msg);
            finalTextRef.current.set(msg.item_id, "");
            setErrorMsg("Part of your answer could not be transcribed.");
            flush();
            if (finishTimerRef.current) finishIfDrained();
            break;
          case "error":
            // Committing an empty buffer on Stop is expected when you were silent.
            if (msg.error?.code === "input_audio_buffer_commit_empty") {
              awaitingFinalCommitRef.current = false;
              if (finishTimerRef.current) finishIfDrained();
              break;
            }
            console.error("Dictation error event:", msg);
            setErrorMsg(msg.error?.message ?? "Voice input error");
            break;
        }
      });

      const offer = await pc.createOffer();
      await pc.setLocalDescription(offer);
      const sdpResponse = await fetch(token.webrtc_url, {
        method: "POST",
        body: offer.sdp,
        headers: {
          Authorization: `Bearer ${token.client_secret}`,
          "Content-Type": "application/sdp",
        },
      });
      if (!sdpResponse.ok) {
        throw new Error(
          `Voice connection failed: ${sdpResponse.status} ${await sdpResponse.text()}`,
        );
      }
      await pc.setRemoteDescription({
        type: "answer",
        sdp: await sdpResponse.text(),
      });
    } catch (err) {
      console.error("Dictation failed to start:", err);
      setErrorMsg(err instanceof Error ? err.message : String(err));
      setStatus("error");
      close();
    }
  }, [
    roleId,
    projectId,
    record,
    close,
    clearRecording,
    flush,
    renderInterim,
    finishIfDrained,
  ]);

  /** Stop listening, but keep the connection until the last words are transcribed. */
  const stop = useCallback(() => {
    const dc = dcRef.current;
    if (!dc || dc.readyState !== "open") {
      close();
      setStatus("idle");
      return;
    }
    if (listenStartRef.current !== null) {
      setListenedMs(Math.round(performance.now() - listenStartRef.current));
    }
    stopRecorder();
    streamRef.current?.getTracks().forEach((t) => (t.enabled = false));
    // Turn whatever is still buffered into a final segment.
    awaitingFinalCommitRef.current = true;
    dc.send(JSON.stringify({ type: "input_audio_buffer.commit" }));
    setStatus("finishing");
    finishTimerRef.current = setTimeout(() => {
      close();
      setInterim("");
      setStatus("idle");
      onFinishedRef.current?.();
    }, FINISH_TIMEOUT_MS);
  }, [close, stopRecorder]);

  useEffect(
    () => () => {
      close();
      if (recordingUrlRef.current) URL.revokeObjectURL(recordingUrlRef.current);
    },
    [close],
  );

  return {
    status,
    errorMsg,
    interim,
    /** Local blob URL of the last answer; null until recording stops. */
    recordingUrl,
    /** How long the microphone was open for the last answer. */
    listenedMs,
    start,
    stop,
    clearRecording,
  };
}
