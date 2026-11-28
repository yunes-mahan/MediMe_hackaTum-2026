"use client";

import { useEffect, useRef, useState } from "react";
import { Pause, Play, X } from "lucide-react";
import type { Finding } from "@/lib/api";

/**
 * What the patient shows in the call: an examination image, or a sound the
 * student plays when ready (nothing plays by itself).
 */
export function FindingStage({
  finding,
  patientName,
  onClose,
  reserveRight = false,
}: {
  finding: Finding;
  patientName: string;
  onClose?: () => void;
  /** Keep the right column free for the video tiles (patient and you) on wider screens. */
  reserveRight?: boolean;
}) {
  return (
    <figure className="relative flex size-full flex-col overflow-hidden rounded-2xl bg-slate-900 ring-1 ring-white/10">
      <figcaption className="flex items-center justify-between gap-3 px-4 py-2 text-sm text-white/80">
        <span>
          {patientName} {finding.kind === "image" ? "shows you" : "lets you hear"}:{" "}
          <span className="font-medium text-white">{finding.title}</span>
        </span>
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            className="flex items-center gap-1 rounded-full bg-white/10 px-3 py-1 text-xs hover:bg-white/20"
          >
            <X aria-hidden className="size-3.5" />
            Done
          </button>
        )}
      </figcaption>
      {/* A box of definite size: the image fits inside it whole (any size or shape), never cropped or overflowing. */}
      <div className={`relative min-h-0 flex-1 ${reserveRight ? "sm:mr-60" : ""}`}>
        {finding.kind === "image" ? (
          // eslint-disable-next-line @next/next/no-img-element -- signed link to a local file
          <img src={finding.url} alt={finding.title} className="absolute inset-0 size-full object-contain p-3 sm:p-4" />
        ) : (
          <div className="absolute inset-0 grid place-items-center p-4">
            <SoundPlayer key={finding.url} url={finding.url} />
          </div>
        )}
      </div>
      {finding.credit && <p className="px-4 pb-2 text-[10px] text-white/50">{finding.credit}</p>}
    </figure>
  );
}

function SoundPlayer({ url }: { url: string }) {
  const audio = useRef<HTMLAudioElement | null>(null);
  const [playing, setPlaying] = useState(false);
  const [progress, setProgress] = useState(0);
  useEffect(() => {
    const el = audio.current;
    return () => el?.pause();
  }, []);
  const toggle = () => {
    const el = audio.current;
    if (!el) return;
    if (el.paused) void el.play();
    else el.pause();
  };
  return (
    <div className="flex w-full max-w-sm flex-col items-center gap-4 text-white">
      <audio
        ref={audio}
        src={url}
        preload="auto"
        onPlay={() => setPlaying(true)}
        onPause={() => setPlaying(false)}
        onEnded={() => setPlaying(false)}
        onTimeUpdate={(e) => {
          const el = e.currentTarget;
          setProgress(el.duration ? el.currentTime / el.duration : 0);
        }}
      />
      <button
        type="button"
        onClick={toggle}
        aria-label={playing ? "Pause" : "Play the sound"}
        className="grid size-20 place-items-center rounded-full bg-white/15 transition hover:bg-white/25"
      >
        {playing ? <Pause className="size-8" /> : <Play className="size-8 translate-x-0.5" />}
      </button>
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/15" aria-hidden>
        <div className="h-full bg-emerald-400 transition-[width]" style={{ width: `${progress * 100}%` }} />
      </div>
      <p className="text-sm text-white/60">{playing ? "Listening…" : "Press play when you are ready to listen."}</p>
    </div>
  );
}
