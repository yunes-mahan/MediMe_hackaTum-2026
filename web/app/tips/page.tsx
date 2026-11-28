"use client";

import { VideoShelf } from "@/components/videos/video-shelf";

/** General interview tips from colleagues and managers. Company videos are on each company's pages. */
export default function TipsPage() {
  return (
    <div className="mx-auto max-w-6xl space-y-6 px-6 py-10">
      <section>
        <h1 className="text-2xl font-bold tracking-tight">Tips</h1>
        <p className="mt-2 max-w-2xl text-muted-foreground">
          Short videos on how to do well in interviews. Videos about a specific company are shown with that
          company in Practice and before a live interview.
        </p>
      </section>
      <VideoShelf company={null} />
    </div>
  );
}
