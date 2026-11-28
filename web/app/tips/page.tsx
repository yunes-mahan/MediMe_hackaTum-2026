"use client";

import { VideoShelf } from "@/components/videos/video-shelf";

/** Tip videos on talking with patients. */
export default function TipsPage() {
  return (
    <div className="mx-auto max-w-6xl space-y-6 px-6 py-10">
      <section>
        <h1 className="text-2xl font-bold tracking-tight">Tips</h1>
        <p className="mt-2 max-w-2xl text-muted-foreground">
          Short videos on talking with patients: taking a history, breaking bad news, consent and more.
        </p>
      </section>
      <VideoShelf />
    </div>
  );
}
