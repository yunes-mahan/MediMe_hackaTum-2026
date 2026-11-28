"use client";

import { useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { putFile } from "@/lib/fileUpload";
import { Button } from "@/components/ui/button";
import { Field, TextInput } from "@/components/form/fields";
import { errorText } from "@/components/auth/auth-form";

const MAX_BYTES = 500 * 1024 * 1024;

type Meta = { duration: number; width: number; height: number; poster: Blob };

/** Length, size and a frame at 1 s, read in this browser: nothing leaves it before Upload. */
function readVideo(file: File): Promise<Meta> {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const video = document.createElement("video");
    video.preload = "auto";
    video.muted = true;
    video.src = url;
    const fail = () => {
      URL.revokeObjectURL(url);
      reject(new Error("This file cannot be played in the browser. Use an MP4 (H.264) video."));
    };
    video.onerror = fail;
    video.onloadedmetadata = () => {
      video.currentTime = Math.min(1, video.duration / 2);
    };
    video.onseeked = () => {
      const canvas = document.createElement("canvas");
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      canvas.getContext("2d")?.drawImage(video, 0, 0);
      canvas.toBlob(
        (poster) => {
          URL.revokeObjectURL(url);
          if (!poster) return fail();
          resolve({ duration: video.duration, width: video.videoWidth, height: video.videoHeight, poster });
        },
        "image/jpeg",
        0.85,
      );
    };
  });
}

/** Add a tip video (people with Add videos). */
export function AddVideo({ onClose }: { onClose: () => void }) {
  const queryClient = useQueryClient();
  const fileRef = useRef<HTMLInputElement>(null);
  const posterRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [ownPoster, setOwnPoster] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [consent, setConsent] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const poster = ownPoster ?? meta?.poster ?? null;
  const [posterUrl, setPosterUrl] = useState<string | null>(null);

  const pick = async (f: File | undefined) => {
    setError(null);
    setMeta(null);
    setFile(null);
    if (!f) return;
    if (f.type !== "video/mp4") return setError("Only MP4 videos (H.264) are supported.");
    if (f.size > MAX_BYTES) return setError("The video is larger than 500 MB.");
    try {
      const m = await readVideo(f);
      setFile(f);
      setMeta(m);
      setPosterUrl(URL.createObjectURL(ownPoster ?? m.poster));
      if (!title) setTitle(f.name.replace(/\.mp4$/i, "").replace(/[-_]+/g, " "));
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const pickPoster = (f: File | undefined) => {
    if (!f) return;
    if (!["image/jpeg", "image/png"].includes(f.type) || f.size > 2 * 1024 * 1024)
      return setError("The preview must be a JPEG or PNG image up to 2 MB.");
    setOwnPoster(f);
    setPosterUrl(URL.createObjectURL(f));
  };

  const upload = async () => {
    if (!file || !meta || !poster || !consent || !title.trim()) return;
    setError(null);
    setProgress(0);
    try {
      const posterType = poster.type === "image/png" ? "image/png" : "image/jpeg";
      const created = await api.createVideo({
        title: title.trim(),
        description: description.trim() || null,
        duration_s: meta.duration,
        width: meta.width,
        height: meta.height,
        size_bytes: file.size,
        content_type: "video/mp4",
        poster_type: posterType,
        consent: true,
      });
      await putFile(created.poster.url, created.poster.headers, poster);
      await putFile(created.video.url, created.video.headers, file, setProgress);
      await api.completeVideo(created.id);
      await queryClient.invalidateQueries({ queryKey: ["videos"] });
      onClose();
    } catch (e) {
      const detail = e instanceof ApiError ? (e.body as { detail?: unknown })?.detail : null;
      setError(typeof detail === "string" ? detail : (e as Error).message);
      setProgress(null);
    }
  };

  const busy = progress !== null;
  return (
    <div className="space-y-3 rounded-lg border bg-muted/30 p-4 text-sm">
      <p className="font-medium">Add a tip video</p>
      <input ref={fileRef} type="file" accept="video/mp4" className="sr-only" onChange={(e) => pick(e.target.files?.[0])} />
      <input
        ref={posterRef}
        type="file"
        accept="image/jpeg,image/png"
        className="sr-only"
        onChange={(e) => pickPoster(e.target.files?.[0])}
      />
      <div className="flex flex-wrap items-center gap-3">
        <Button type="button" variant="outline" size="sm" disabled={busy} onClick={() => fileRef.current?.click()}>
          {file ? "Choose another video" : "Choose an MP4 video"}
        </Button>
        {file && meta && (
          <span className="text-muted-foreground">
            {file.name} · {Math.round(meta.duration)} s · {(file.size / 1024 / 1024).toFixed(1)} MB
          </span>
        )}
      </div>
      {posterUrl && (
        <div className="flex flex-wrap items-end gap-3">
          {/* eslint-disable-next-line @next/next/no-img-element -- local preview */}
          <img src={posterUrl} alt="Preview image" className="h-24 rounded border object-cover" />
          <Button type="button" variant="ghost" size="sm" disabled={busy} onClick={() => posterRef.current?.click()}>
            Use my own preview image
          </Button>
        </div>
      )}
      <Field label="Title" required>
        {(id, invalid) => <TextInput id={id} invalid={invalid} value={title} onChange={setTitle} maxLength={100} />}
      </Field>
      <Field label="Short description">
        {(id, invalid) => <TextInput id={id} invalid={invalid} value={description} onChange={setDescription} maxLength={200} />}
      </Field>
      <label className="flex items-start gap-2">
        <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-0.5" />
        <span>Everyone who can be seen or heard in this video agreed to it being shared in this tool.</span>
      </label>
      {error && <p className="text-destructive">{error}</p>}
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" size="sm" disabled={!file || !consent || !title.trim() || busy} onClick={upload}>
          {busy ? (
            <>
              <Loader2 className="size-4 animate-spin" /> Uploading {Math.round((progress ?? 0) * 100)}%
            </>
          ) : (
            "Upload"
          )}
        </Button>
        <Button type="button" size="sm" variant="ghost" disabled={busy} onClick={onClose}>
          Cancel
        </Button>
      </div>
    </div>
  );
}

/** Add a tip video by YouTube link. It plays in a privacy-enhanced embed; nothing is uploaded. */
export function AddYouTube({ onClose }: { onClose: () => void }) {
  const queryClient = useQueryClient();
  const [url, setUrl] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const add = useMutation({
    mutationFn: () => api.addYouTubeVideo({ url: url.trim(), title: title.trim(), description: description.trim() || null }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["videos"] });
      onClose();
    },
  });
  return (
    <div className="space-y-3 rounded-2xl border p-4 text-sm">
      <p className="font-medium">Add a YouTube video</p>
      <Field label="YouTube link">
        {(id, invalid) => (
          <TextInput id={id} invalid={invalid} value={url} onChange={setUrl} placeholder="https://www.youtube.com/watch?v=…" />
        )}
      </Field>
      <Field label="Title">
        {(id, invalid) => <TextInput id={id} invalid={invalid} value={title} onChange={setTitle} maxLength={100} />}
      </Field>
      <Field label="Description (optional)">
        {(id, invalid) => (
          <TextInput id={id} invalid={invalid} value={description} onChange={setDescription} maxLength={200} />
        )}
      </Field>
      <p className="text-xs text-muted-foreground">
        Plays from YouTube in privacy-enhanced mode: YouTube sets no cookies until someone presses play.
      </p>
      {add.error && <p className="text-destructive">{errorText(add.error)}</p>}
      <div className="flex gap-2">
        <Button onClick={() => add.mutate()} disabled={!url.trim() || !title.trim() || add.isPending}>
          {add.isPending ? "Adding…" : "Add"}
        </Button>
        <Button variant="ghost" onClick={onClose}>
          Cancel
        </Button>
      </div>
    </div>
  );
}
