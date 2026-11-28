"use client";

import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Save, Video } from "lucide-react";
import { api } from "@/lib/api";
import type { Recording } from "@/lib/callRecorder";
import { saveRecording } from "@/lib/saveRecording";
import { Button, buttonVariants } from "@/components/ui/button";
import { errorText } from "@/components/auth/auth-form";

/**
 * A video or audio recording that also seeks in Chrome's WebM files: they have
 * no duration, so the element reports Infinity until it has scanned the file once.
 */
export function MediaPlayer({ src, type }: { src: string; type: string | null }) {
  const ref = useRef<HTMLVideoElement | null>(null);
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
  if (type?.startsWith("audio")) {
    return <audio ref={ref as unknown as React.Ref<HTMLAudioElement>} controls preload="metadata" src={src} className="w-full" />;
  }
  return <video ref={ref} controls playsInline preload="metadata" src={src} className="w-full rounded-xl bg-black" />;
}

function extension(mimeType: string): string {
  return mimeType.includes("mp4") ? "mp4" : "webm";
}

/**
 * After the call: the recording made in this browser. It is saved with the
 * conversation by itself (local storage on this server), so it is in the
 * history later; it can also be downloaded.
 */
export function LocalRecording({ sessionId, recording }: { sessionId: string; recording: Recording }) {
  const queryClient = useQueryClient();
  const [progress, setProgress] = useState(0);
  const save = useMutation({
    mutationFn: () => saveRecording(sessionId, recording.url, setProgress),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["my-patient-sessions"] });
      void queryClient.invalidateQueries({ queryKey: ["recording", sessionId] });
    },
  });
  // Save once, right away; a failed upload offers "Try again".
  const started = useRef(false);
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    save.mutate();
  }, [save]);
  return (
    <section className="rounded-2xl border bg-card p-5">
      <h2 className="flex items-center gap-2 font-semibold">
        <Video aria-hidden className="size-5 text-primary" />
        Recording of this call
      </h2>
      <div className="mt-3">
        <MediaPlayer src={recording.url} type={recording.mimeType} />
      </div>
      {recording.truncated && <p className="mt-2 text-xs text-muted-foreground">Recording stopped after 60 minutes.</p>}
      <div className="mt-3 flex flex-wrap items-center gap-2">
        {save.isSuccess && (
          <p className="text-sm text-success">Saved in your history. Tutors you share it with can watch it too.</p>
        )}
        {save.isPending && <p className="text-sm text-muted-foreground">Saving in your history… {Math.round(progress * 100)} %</p>}
        {save.isError && (
          <Button onClick={() => save.mutate()}>
            <Save aria-hidden className="size-4" />
            Try again
          </Button>
        )}
        <a
          href={recording.url}
          download={`conversation-${sessionId.slice(0, 8)}.${extension(recording.mimeType)}`}
          className={buttonVariants({ variant: "outline" })}
        >
          <Download aria-hidden className="size-4" />
          Download
        </a>
      </div>
      {save.isError && (
        <p className="mt-2 text-xs text-muted-foreground">
          Not saved yet: it is only in this browser and gone when you leave or reload the page.
        </p>
      )}
      {save.error && <p className="mt-2 text-sm text-destructive">{errorText(save.error)}</p>}
    </section>
  );
}

/** A recording saved with the conversation (student or tutor). */
export function SavedRecordingView({ sessionId }: { sessionId: string }) {
  const saved = useQuery({ queryKey: ["recording", sessionId], queryFn: () => api.savedRecording(sessionId) });
  if (!saved.data) return null;
  return (
    <section className="rounded-2xl border bg-card p-5">
      <h2 className="flex items-center gap-2 font-semibold">
        <Video aria-hidden className="size-5 text-primary" />
        Recording of this call
      </h2>
      <div className="mt-3">
        <MediaPlayer src={saved.data.url} type={saved.data.content_type} />
      </div>
    </section>
  );
}
