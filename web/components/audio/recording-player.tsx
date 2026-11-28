"use client";

import { useEffect, useRef } from "react";

/**
 * Seekable player for a MediaRecorder blob URL.
 *
 * Chrome writes WebM recordings without a duration, so the element reports
 * Infinity and the seek bar does not work. Seeking far past the end once makes
 * the browser scan the file and learn the real duration; then we jump back.
 */
export function RecordingPlayer({ src, label }: { src: string; label: string }) {
  const ref = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const onLoaded = () => {
      if (el.duration !== Infinity) return;
      const reset = () => {
        el.removeEventListener("durationchange", reset);
        el.currentTime = 0;
      };
      el.addEventListener("durationchange", reset);
      el.currentTime = 1e101;
    };
    el.addEventListener("loadedmetadata", onLoaded);
    return () => el.removeEventListener("loadedmetadata", onLoaded);
  }, [src]);

  return (
    <div className="space-y-1">
      <p className="text-sm font-medium">{label}</p>
      <audio ref={ref} controls preload="metadata" src={src} className="w-full" />
      <p className="text-xs text-muted-foreground">
        Kept only in this browser. It is gone when you leave or reload the page.
      </p>
    </div>
  );
}
