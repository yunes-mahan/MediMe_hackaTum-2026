"use client";

import { useState } from "react";
import { Loader2, Play } from "lucide-react";
import { api, type Video } from "@/lib/api";

function duration(seconds: number): string {
  const s = Math.round(seconds);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/**
 * Like on YouTube: only the preview image loads with the page. The <video>
 * element (and its link) is created when Play is pressed, so reloading or
 * switching tabs never downloads the video again.
 */
export function VideoCard({ video, actions }: { video: Video; actions?: React.ReactNode }) {
  const [src, setSrc] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const play = async () => {
    setLoading(true);
    setError(null);
    try {
      setSrc((await api.playVideo(video.id)).url);
    } catch {
      setError("The video could not be loaded. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <figure className="overflow-hidden rounded-2xl border bg-card">
      <div className="relative aspect-video bg-muted">
        {src && video.source === "youtube" ? (
          <iframe
            src={src}
            title={video.title}
            allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
            allowFullScreen
            referrerPolicy="strict-origin-when-cross-origin"
            className="size-full bg-black"
          />
        ) : src ? (
          <video src={src} poster={video.poster_url} controls autoPlay preload="metadata" className="size-full bg-black" />
        ) : (
          <button
            type="button"
            onClick={play}
            disabled={loading}
            aria-label={`Play ${video.title}`}
            className="group absolute inset-0 flex items-center justify-center"
          >
            {/* eslint-disable-next-line @next/next/no-img-element -- private, short-lived link */}
            <img src={video.poster_url} alt="" className="absolute inset-0 size-full object-cover" />
            <span className="relative flex size-14 items-center justify-center rounded-full bg-black/70 text-white transition group-hover:scale-105">
              {loading ? <Loader2 className="size-6 animate-spin" /> : <Play className="ml-0.5 size-6" />}
            </span>
            <span className="absolute bottom-2 right-2 rounded bg-black/70 px-1.5 py-0.5 text-xs text-white">
              {video.source === "youtube" ? "YouTube" : duration(video.duration_s)}
            </span>
          </button>
        )}
      </div>
      <figcaption className="space-y-1 p-3 text-sm">
        <p className="font-medium">{video.title}</p>
        {video.description && <p className="text-muted-foreground">{video.description}</p>}
        {error && <p className="text-destructive">{error}</p>}
        {actions}
      </figcaption>
    </figure>
  );
}
