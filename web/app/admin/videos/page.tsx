"use client";

import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type AdminVideo } from "@/lib/api";
import { can } from "@/lib/permissions";
import { putToBlob } from "@/lib/blobUpload";
import { Button } from "@/components/ui/button";
import { DeleteButton, errorText, Pill } from "@/components/admin/shared";
import { VideoCard } from "@/components/videos/video-card";
import { VideoShelf } from "@/components/videos/video-shelf";
import { formatDate } from "@/lib/format";

/** All tip videos, general and per company: replace the preview or remove. */
export default function AdminVideosPage() {
  const videos = useQuery({ queryKey: ["videos", "admin"], queryFn: api.adminVideos });
  const me = useQuery({ queryKey: ["me"], queryFn: api.me, staleTime: 60_000 });
  return (
    <div className="space-y-6">
      <p className="text-sm text-muted-foreground">
        Company videos are added with the + in that company&apos;s Practice page; general ones here or on the
        Tips page. Videos are stored privately and never sent to any AI.
      </p>
      {can(me.data, "videos.add") && <VideoShelf company={null} title="General videos" />}
      {videos.error && <p className="text-sm text-destructive">{errorText(videos.error)}</p>}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {(videos.data ?? []).map((v) => (
          <AdminVideoCard key={v.id} video={v} mayRemove={can(me.data, "videos.remove", v.company)} />
        ))}
      </div>
      {videos.data?.length === 0 && <p className="text-sm text-muted-foreground">No videos yet.</p>}
    </div>
  );
}

function AdminVideoCard({ video: v, mayRemove }: { video: AdminVideo; mayRemove: boolean }) {
  const queryClient = useQueryClient();
  const inputRef = useRef<HTMLInputElement>(null);
  const [error, setError] = useState<string | null>(null);
  const refresh = () => void queryClient.invalidateQueries({ queryKey: ["videos"] });
  const remove = useMutation({ mutationFn: () => api.deleteVideo(v.id), onSuccess: refresh });
  const poster = useMutation({
    mutationFn: async (file: File) => {
      const type = file.type === "image/png" ? "image/png" : "image/jpeg";
      const { poster_blob, upload } = await api.replacePosterLink(v.id, type);
      await putToBlob(upload.url, upload.headers, file);
      return api.completePoster(v.id, poster_blob);
    },
    onSuccess: refresh,
    onError: (e) => setError(errorText(e)),
  });

  return (
    <VideoCard
      video={v}
      actions={
        <div className="space-y-2 pt-1">
          <div className="flex flex-wrap gap-1.5 text-muted-foreground">
            <Pill>{v.company ?? "General"}</Pill>
            <Pill>{(v.size_bytes / 1024 / 1024).toFixed(1)} MB</Pill>
            {v.uploaded_by && <Pill>by {v.uploaded_by}</Pill>}
            {v.created_at && <Pill>{formatDate(v.created_at)}</Pill>}
          </div>
          <input
            ref={inputRef}
            type="file"
            accept="image/jpeg,image/png"
            className="sr-only"
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = "";
              setError(null);
              if (file) poster.mutate(file);
            }}
          />
          {mayRemove && (
          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="outline" disabled={poster.isPending} onClick={() => inputRef.current?.click()}>
              {poster.isPending ? "Uploading…" : "Replace preview"}
            </Button>
            <DeleteButton
              pending={remove.isPending}
              confirmText={`Remove "${v.title}"? The video and its preview are deleted for everyone.`}
              onDelete={() => remove.mutate()}
            />
          </div>
          )}
          {(error || remove.error) && <p className="text-destructive">{error ?? errorText(remove.error)}</p>}
        </div>
      }
    />
  );
}
