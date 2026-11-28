"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { api, type Video } from "@/lib/api";
import { can } from "@/lib/permissions";
import { DeleteButton, errorText } from "@/components/admin/shared";
import { AddVideo, AddYouTube } from "@/components/videos/add-video";
import { VideoCard } from "@/components/videos/video-card";

/**
 * Tip videos. People who may add videos get a +, those who may remove them a
 * Remove button; for everyone else it shows nothing when there are none.
 */
export function VideoShelf({ title }: { title?: string }) {
  const me = useQuery({ queryKey: ["me"], queryFn: api.me, staleTime: 60_000 });
  const videos = useQuery({ queryKey: ["videos", "all"], queryFn: api.listVideos });
  const [adding, setAdding] = useState<"upload" | "youtube" | null>(null);
  const mayAdd = can(me.data, "videos.add");
  const mayRemove = can(me.data, "videos.remove");
  const items = videos.data ?? [];
  if (!items.length && !mayAdd) return null;

  return (
    <section className="space-y-3">
      {title && <h2 className="text-lg font-semibold">{title}</h2>}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {items.map((v) => (
          <VideoCard key={v.id} video={v} actions={mayRemove ? <RemoveVideo video={v} /> : undefined} />
        ))}
        {mayAdd && !adding && (
          <div className="flex aspect-video flex-col items-center justify-center gap-2 rounded-2xl border border-dashed text-sm text-muted-foreground">
            <button type="button" onClick={() => setAdding("upload")} className="flex items-center gap-2 hover:text-foreground">
              <Plus className="size-4" /> Upload a video
            </button>
            <button type="button" onClick={() => setAdding("youtube")} className="flex items-center gap-2 hover:text-foreground">
              <Plus className="size-4" /> Add a YouTube link
            </button>
          </div>
        )}
      </div>
      {adding === "upload" && <AddVideo onClose={() => setAdding(null)} />}
      {adding === "youtube" && <AddYouTube onClose={() => setAdding(null)} />}
    </section>
  );
}

function RemoveVideo({ video }: { video: Video }) {
  const queryClient = useQueryClient();
  const remove = useMutation({
    mutationFn: () => api.deleteVideo(video.id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["videos"] }),
  });
  return (
    <div className="pt-1">
      <DeleteButton
        pending={remove.isPending}
        confirmText={`Remove "${video.title}"? The video and its preview are deleted for everyone.`}
        onDelete={() => remove.mutate()}
      />
      {remove.error && <p className="text-destructive">{errorText(remove.error)}</p>}
    </div>
  );
}
