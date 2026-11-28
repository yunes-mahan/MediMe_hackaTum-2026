"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { api, type Video } from "@/lib/api";
import { can } from "@/lib/permissions";
import { DeleteButton, errorText } from "@/components/admin/shared";
import { AddVideo } from "@/components/videos/add-video";
import { VideoCard } from "@/components/videos/video-card";

/**
 * Tip videos for one company (or the general ones when company is null).
 * People who may add videos here get a +, those who may remove them a Remove
 * button; for everyone else it shows nothing when there are none.
 */
export function VideoShelf({ company, title }: { company: string | null; title?: string }) {
  const me = useQuery({ queryKey: ["me"], queryFn: api.me, staleTime: 60_000 });
  const videos = useQuery({ queryKey: ["videos", company], queryFn: () => api.listVideos(company) });
  const [adding, setAdding] = useState(false);
  // A general video (company null) needs the permission for all companies.
  const mayAdd = can(me.data, "videos.add", company);
  const mayRemove = can(me.data, "videos.remove", company);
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
          <button
            type="button"
            onClick={() => setAdding(true)}
            className="flex aspect-video items-center justify-center gap-2 rounded-lg border border-dashed text-sm text-muted-foreground hover:text-foreground"
          >
            <Plus className="size-4" /> Add a video{company ? ` about ${company}` : ""}
          </button>
        )}
      </div>
      {adding && <AddVideo company={company} onClose={() => setAdding(false)} />}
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
