"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

/**
 * Question images need the sign-in token, which an <img src> cannot send. Each
 * image is fetched once with the token and shown from a local object URL,
 * shared by every component showing it and released when none does.
 */
type Entry = { url: Promise<string>; users: number; release?: ReturnType<typeof setTimeout> };
const cache = new Map<string, Entry>();

function acquire(imageId: string): Promise<string> {
  let entry = cache.get(imageId);
  if (!entry) {
    const url = apiFetch(`/images/${encodeURIComponent(imageId)}`).then(async (response) => {
      if (!response.ok) throw new Error(`Image could not be loaded (${response.status})`);
      return URL.createObjectURL(await response.blob());
    });
    url.catch(() => cache.delete(imageId)); // a failed load can be retried later
    entry = { url, users: 0 };
    cache.set(imageId, entry);
  }
  if (entry.release) clearTimeout(entry.release);
  entry.users += 1;
  return entry.url;
}

function release(imageId: string) {
  const entry = cache.get(imageId);
  if (!entry) return;
  entry.users -= 1;
  if (entry.users > 0) return;
  // Short delay: the same image often reappears right away (e.g. opening the enlarged view).
  entry.release = setTimeout(() => {
    cache.delete(imageId);
    void entry.url.then(URL.revokeObjectURL, () => {});
  }, 30_000);
}

/** Local URL of a question image, or null while loading; `error` if it failed. */
export function useImageUrl(imageId: string | null): { url: string | null; error: boolean } {
  const [state, setState] = useState<{ id: string | null; url: string | null; error: boolean }>({
    id: null,
    url: null,
    error: false,
  });

  useEffect(() => {
    if (!imageId) return;
    let active = true;
    acquire(imageId).then(
      (url) => active && setState({ id: imageId, url, error: false }),
      () => active && setState({ id: imageId, url: null, error: true }),
    );
    return () => {
      active = false;
      release(imageId);
    };
  }, [imageId]);

  // A result for a previous image id is never shown for the current one.
  return state.id === imageId ? { url: state.url, error: state.error } : { url: null, error: false };
}
