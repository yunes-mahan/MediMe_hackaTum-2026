"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import type { TranscriptLinePayload } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { RecordingPlayer } from "@/components/audio/recording-player";

/** A saved recording, through a 15-minute view link; a new link is fetched if it ran out. */
export function SavedRecording({
  queryKey,
  fetchLink,
  label,
}: {
  queryKey: readonly unknown[];
  fetchLink: () => Promise<{ url: string; content_type: string | null }>;
  label: string;
}) {
  const view = useQuery({
    queryKey,
    queryFn: fetchLink,
    staleTime: 10 * 60_000, // well inside the 15-minute link lifetime
  });
  if (view.error) return <p className="mt-6 text-sm text-destructive">The recording could not be loaded.</p>;
  if (!view.data) return <div aria-hidden className="mt-6 aspect-video w-full animate-pulse rounded-lg bg-muted" />;
  const isAudio = view.data.content_type?.startsWith("audio/");

  return (
    <div className="mt-6">
      {isAudio ? (
        <RecordingPlayer src={view.data.url} label={label} />
      ) : (
        <video
          controls
          playsInline
          src={view.data.url}
          className="w-full rounded-lg bg-black"
          // The link expires after 15 minutes; resuming later fetches a new one.
          // Only when the link is old: a broken file must not reload forever.
          onError={() => {
            if (Date.now() - view.dataUpdatedAt > 12 * 60_000) void view.refetch();
          }}
        />
      )}
    </div>
  );
}

/** Hidden by default; the candidate's lines are labelled with `candidate`. */
export function Transcript({
  lines,
  candidate,
  interviewer,
}: {
  lines: TranscriptLinePayload[];
  candidate: string;
  interviewer: string;
}) {
  const [show, setShow] = useState(false);
  const shown = lines.filter((l) => l.text);
  return (
    <section className="mt-6">
      <Button variant="ghost" size="sm" onClick={() => setShow((s) => !s)}>
        {show ? "Hide transcript" : "Show transcript"}
      </Button>
      {show && (
        <div className="mt-2 space-y-2 rounded-lg border bg-muted/30 p-4 text-sm">
          {shown.length === 0 && <p className="text-muted-foreground">No transcript.</p>}
          {shown.map((line) => (
            <p key={line.id}>
              <span className="font-medium">{line.role === "user" ? candidate : interviewer}:</span> {line.text}
              {line.interrupted && <span className="ml-1 text-xs text-muted-foreground">(interrupted)</span>}
            </p>
          ))}
        </div>
      )}
    </section>
  );
}
