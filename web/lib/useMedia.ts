"use client";

import { useCallback, useEffect, useRef, useState } from "react";

/** Cameras and microphones; labels are only filled in after a permission grant. */
export function useMediaDevices() {
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);

  const refresh = useCallback(async () => {
    if (!navigator.mediaDevices?.enumerateDevices) return;
    setDevices(await navigator.mediaDevices.enumerateDevices());
  }, []);

  useEffect(() => {
    let active = true;
    navigator.mediaDevices?.enumerateDevices().then((list) => {
      if (active) setDevices(list);
    });
    navigator.mediaDevices?.addEventListener("devicechange", refresh);
    return () => {
      active = false;
      navigator.mediaDevices?.removeEventListener("devicechange", refresh);
    };
  }, [refresh]);

  return {
    cameras: devices.filter((d) => d.kind === "videoinput" && d.deviceId),
    microphones: devices.filter((d) => d.kind === "audioinput" && d.deviceId),
    refresh,
  };
}

/**
 * Local camera for the self-view only. Never sent to the AI and never recorded:
 * the stream is attached to a <video> element and nothing else.
 */
export function useCamera() {
  const [stream, setStream] = useState<MediaStream | null>(null);
  const [error, setError] = useState<string | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  // Only the latest request may keep its stream: overlapping starts (e.g. an
  // auto-start run twice by React Strict Mode) must not leave a camera running.
  const requestRef = useRef(0);

  const stop = useCallback(() => {
    requestRef.current += 1; // cancels any start still waiting for permission
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    setStream(null);
  }, []);

  const startCamera = useCallback(
    async (deviceId?: string | null) => {
      const request = ++requestRef.current;
      setError(null);
      try {
        const s = await navigator.mediaDevices.getUserMedia({
          video: deviceId ? { deviceId: { exact: deviceId } } : true,
        });
        if (request !== requestRef.current) {
          s.getTracks().forEach((t) => t.stop()); // superseded meanwhile
          return;
        }
        streamRef.current?.getTracks().forEach((t) => t.stop());
        streamRef.current = s;
        setStream(s);
      } catch (err) {
        if (request !== requestRef.current) return;
        setError(
          err instanceof DOMException && err.name === "NotAllowedError"
            ? "Camera access was blocked. Allow it in the browser's address bar to see yourself."
            : "No camera could be started.",
        );
      }
    },
    [],
  );

  useEffect(() => stop, [stop]);

  return { stream, on: stream !== null, error, start: startCamera, stop };
}

/**
 * Microphone level 0..1 for the pre-join mic check. Opens its own stream and
 * releases it when inactive, so the call can take over the microphone.
 */
export function useMicLevel(active: boolean, deviceId: string | null) {
  const [level, setLevel] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!active) return;
    let stream: MediaStream | null = null;
    let ctx: AudioContext | null = null;
    let frame = 0;
    let last = 0;
    let cancelled = false;

    (async () => {
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          audio: deviceId ? { deviceId: { exact: deviceId } } : true,
        });
        if (cancelled) return;
        ctx = new AudioContext();
        const analyser = ctx.createAnalyser();
        analyser.fftSize = 512;
        ctx.createMediaStreamSource(stream).connect(analyser);
        const buf = new Uint8Array(analyser.fftSize);
        const tick = (now: number) => {
          // ~10 updates per second is enough for a meter; avoids 60 re-renders/s.
          if (now - last > 100) {
            analyser.getByteTimeDomainData(buf);
            let peak = 0;
            for (const v of buf) peak = Math.max(peak, Math.abs(v - 128));
            setLevel(Math.min(1, peak / 64));
            last = now;
          }
          frame = requestAnimationFrame(tick);
        };
        frame = requestAnimationFrame(tick);
        setError(null);
      } catch {
        if (!cancelled) setError("Microphone access was blocked. Allow it in the browser's address bar.");
      }
    })();

    return () => {
      cancelled = true;
      cancelAnimationFrame(frame);
      void ctx?.close();
      stream?.getTracks().forEach((t) => t.stop());
      setLevel(0);
    };
  }, [active, deviceId]);

  return { level, error };
}
