"use client";

import { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { X } from "lucide-react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { VideoCard } from "@/components/videos/video-card";

const KEY = "start-here-dismissed";

function dismissed(): boolean {
  try {
    return window.localStorage.getItem(KEY) === "1";
  } catch {
    return false;
  }
}

/** Home page: the newest general tip video, until the person closes it. */
export function StartHere() {
  const videos = useQuery({ queryKey: ["videos", null], queryFn: () => api.listVideos(null) });
  const first = videos.data?.[0];
  if (!first) return null;
  // Mounted only once a video loaded in the browser, so reading storage here is safe.
  return <Card key={first.id} video={first} count={videos.data!.length} />;
}

function Card({ video, count }: { video: NonNullable<Awaited<ReturnType<typeof api.listVideos>>[number]>; count: number }) {
  const [hidden, setHidden] = useState(dismissed);
  if (hidden) return null;
  const close = () => {
    try {
      window.localStorage.setItem(KEY, "1");
    } catch {
      // Storage blocked: it just shows again next time.
    }
    setHidden(true);
  };
  return (
    <section className="mb-10 rounded-lg border p-4">
      <div className="mb-3 flex items-center justify-between gap-2">
        <h2 className="font-semibold">Start here</h2>
        <Button type="button" size="icon-sm" variant="ghost" onClick={close} aria-label="Close Start here">
          <X className="size-4" />
        </Button>
      </div>
      <div className="grid items-start gap-4 sm:grid-cols-2">
        <VideoCard video={video} />
        <p className="text-sm text-muted-foreground">
          A few minutes on what makes a good interview.{" "}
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
