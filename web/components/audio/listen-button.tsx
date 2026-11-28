"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";

/** Compact play/pause control for a short local recording (one answer). */
export function ListenButton({
  src,
  durationMs,
}: {
  src: string;
  /** Known length, shown on the button; recordings don't report it reliably. */
  durationMs: number | null;
}) {
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    const audio = new Audio(src);
    audioRef.current = audio;
    const onEnd = () => setPlaying(false);
    audio.addEventListener("ended", onEnd);
    audio.addEventListener("pause", onEnd);
    return () => {
      audio.pause();
      audio.removeEventListener("ended", onEnd);
      audio.removeEventListener("pause", onEnd);
      audioRef.current = null;
    };
  }, [src]);

  const toggle = () => {
    const audio = audioRef.current;
    if (!audio) return;
    if (playing) {
      audio.pause();
      return;
    }
    audio.currentTime = 0;
    void audio.play().then(
      () => setPlaying(true),
      (err) => console.error("Playback failed:", err),
    );
  };

  const length =
    durationMs !== null
      ? ` (${Math.floor(durationMs / 60000)}:${String(Math.round(durationMs / 1000) % 60).padStart(2, "0")})`
      : "";

  return (
    <Button variant="outline" size="sm" onClick={toggle}>
      {playing ? "Stop" : `Listen to your answer${length}`}
    </Button>
  );
}
