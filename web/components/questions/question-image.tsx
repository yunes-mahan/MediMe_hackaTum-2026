"use client";

import { useRef } from "react";
import { Maximize2, X } from "lucide-react";
import { useImageUrl } from "@/lib/useImageUrl";
import { cn } from "@/lib/utils";

type Props = {
  imageId: string;
  /** AI description; doubles as alt text for screen readers. */
  description: string | null;
  className?: string;
};

/** Image that belongs to a question (e.g. a plot). Click to view it full size. */
export function QuestionImage({ imageId, description, className }: Props) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const alt = description ?? "Image for this question";
  const { url, error } = useImageUrl(imageId);

  if (error) {
    return <p className="text-sm text-muted-foreground">The image could not be loaded.</p>;
  }
  if (!url) {
    // Placeholder while the image loads with the sign-in token.
    return <div aria-hidden className={cn("h-40 w-64 max-w-full animate-pulse rounded-md border bg-muted", className)} />;
  }

  return (
    <>
      <button
        type="button"
        onClick={() => dialogRef.current?.showModal()}
        className="group relative block w-fit max-w-full overflow-hidden rounded-md border bg-white"
        aria-label="Enlarge image"
      >
        {/* eslint-disable-next-line @next/next/no-img-element -- served by our API, not optimizable by next/image */}
        <img src={url} alt={alt} className={cn("w-auto object-contain", className)} />
        <span className="absolute right-2 top-2 rounded bg-background/80 p-1 opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100">
          <Maximize2 className="h-4 w-4" />
        </span>
      </button>

      <dialog
        ref={dialogRef}
        onClick={(e) => e.target === dialogRef.current && dialogRef.current?.close()}
        className="m-auto max-h-[95vh] max-w-[95vw] rounded-lg bg-white p-0 backdrop:bg-black/70"
      >
        <button
          type="button"
          onClick={() => dialogRef.current?.close()}
          className="absolute right-2 top-2 rounded bg-background/80 p-1"
          aria-label="Close"
        >
          <X className="h-4 w-4" />
        </button>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={url} alt={alt} className="max-h-[95vh] max-w-[95vw] object-contain" />
      </dialog>
    </>
  );
}
