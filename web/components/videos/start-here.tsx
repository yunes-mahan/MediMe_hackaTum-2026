"use client";

import { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { X } from "lucide-react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { VideoCard } from "@/components/videos/video-card";

// Per video: when an admin features another one, it shows again.
const key = (id: string) => `start-here-dismissed:${id}`;

function dismissed(id: string): boolean {
  try {
    return window.localStorage.getItem(key(id)) === "1";
  } catch {
    return false;
  }
}

/** Home page: the video an admin chose (or the newest), until the person closes it. No autoplay. */
export function StartHere() {
  const videos = useQuery({ queryKey: ["videos", "all"], queryFn: api.listVideos });
  const first = videos.data?.find((v) => v.featured) ?? videos.data?.[0];
  if (!first) return null;
  // Mounted only once a video loaded in the browser, so reading storage here is safe.
  return <Card key={first.id} video={first} count={videos.data!.length} />;
}

function Card({ video, count }: { video: NonNullable<Awaited<ReturnType<typeof api.listVideos>>[number]>; count: number }) {
  const [hidden, setHidden] = useState(() => dismissed(video.id));
  if (hidden) return null;
  const close = () => {
    try {
      window.localStorage.setItem(key(video.id), "1");
    } catch {
      // Storage blocked: it just shows again next time.
    }
    setHidden(true);
  };
  return (
    <section className="rounded-2xl border bg-card p-5">
      <div className="mb-3 flex items-center justify-between gap-2">
        <h2 className="font-semibold">Start here</h2>
        <Button type="button" size="icon-sm" variant="ghost" onClick={close} aria-label="Close Start here">
          <X className="size-4" />
        </Button>
      </div>
      <div className="grid items-start gap-4 sm:grid-cols-2">
        <VideoCard video={video} />
        <p className="text-sm text-muted-foreground">
          A few minutes on what makes a good conversation with a patient.{" "}
          {count > 1 && (
            <Link href="/tips" className="underline underline-offset-2 hover:text-foreground">
              More videos on the Tips page
            </Link>
          )}
        </p>
      </div>
    </section>
  );
}
