"use client";

import { useEffect, useRef, useState } from "react";
import { MicOff } from "lucide-react";

export function initials(name: string): string {
  const parts = name.split(/\s+/).filter(Boolean);
  return ((parts[0]?.[0] ?? "") + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase() || "?";
}

/** Round avatar with a pulsing ring while the person speaks (Teams/Zoom style). */
export function Avatar({
  name,
  speaking,
  size = "lg",
  portrait = null,
}: {
  name: string;
  speaking: boolean;
  size?: "sm" | "lg";
  /** Image URL of the patient; initials when there is none. */
  portrait?: string | null;
}) {
  const dims = size === "lg" ? "size-40 text-4xl sm:size-48" : "size-14 text-lg";
  return (
    <div className="relative grid place-items-center">
      {/* Outer glow only while speaking; motion-safe respects reduced-motion settings. */}
      <span
        aria-hidden
        className={`absolute inset-0 rounded-full transition-all duration-200 ${
          speaking ? "scale-110 ring-4 ring-emerald-400/80 motion-safe:animate-pulse" : "scale-100 ring-0"
        }`}
      />
      {portrait ? (
        // eslint-disable-next-line @next/next/no-img-element -- small static portrait
        <img src={portrait} alt="" className={`${dims} rounded-full object-cover`} />
      ) : (
        <div className={`${dims} grid place-items-center rounded-full bg-slate-600 font-semibold text-white`}>
          {initials(name)}
        </div>
      )}
    </div>
  );
}

/** A call participant tile: name label bottom-left, speaking border, optional video. */
export function Tile({
  name,
  speaking,
  muted = false,
  stream = null,
  mirrored = false,
  size = "lg",
  fitVideo = false,
  portrait = null,
  className = "",
}: {
  name: string;
  portrait?: string | null;
  speaking: boolean;
  muted?: boolean;
  stream?: MediaStream | null;
  mirrored?: boolean;
  size?: "sm" | "lg";
  /** Tile takes the camera's own shape (4:3, 16:9, portrait), so nothing is cropped. */
  fitVideo?: boolean;
  className?: string;
}) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [aspect, setAspect] = useState<number | null>(null);
  useEffect(() => {
    if (videoRef.current) videoRef.current.srcObject = stream;
  }, [stream]);

  return (
    <div
      style={fitVideo ? { aspectRatio: stream && aspect ? aspect : 16 / 9 } : undefined}
      className={`relative overflow-hidden rounded-2xl bg-gradient-to-b from-slate-800 to-slate-900 transition-shadow ${
        speaking ? "ring-2 ring-emerald-400" : "ring-1 ring-white/10"
      } ${className}`}
    >
      {stream ? (
        <video
          ref={videoRef}
          autoPlay
          playsInline
          muted // self-view: never play your own audio back
          onLoadedMetadata={(e) => {
            const v = e.currentTarget;
            if (v.videoWidth && v.videoHeight) setAspect(v.videoWidth / v.videoHeight);
          }}
          className={`size-full ${fitVideo ? "object-contain" : "object-cover"} ${mirrored ? "-scale-x-100" : ""}`}
        />
      ) : (
        <div className="grid size-full place-items-center">
          <Avatar name={name} speaking={speaking} size={size} portrait={portrait} />
        </div>
      )}
      <div className="absolute bottom-2 left-2 flex items-center gap-1.5 rounded bg-black/60 px-2 py-0.5 text-xs text-white">
        {muted && <MicOff className="size-3.5 text-red-400" aria-label="Muted" />}
        {name}
      </div>
    </div>
  );
}
