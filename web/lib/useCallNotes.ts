"use client";

import { useEffect, useRef, useState } from "react";
import { api, type CallNotes } from "@/lib/api";

const EMPTY: CallNotes = { text: "", items: [] };

/** The call's notes, saved shortly after each change (before, during and after the call). */
export function useCallNotes(sessionId: string) {
  const [notes, setNotesState] = useState<CallNotes>(EMPTY);
  const [fromPrevious, setFromPrevious] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [state, setState] = useState<"idle" | "saving" | "saved" | "error">("idle");
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const latest = useRef<CallNotes>(EMPTY);

  useEffect(() => {
    let alive = true;
    api
      .callNotes(sessionId)
      .then((n) => {
        if (!alive) return;
        latest.current = { text: n.text, items: n.items };
        setNotesState(latest.current);
        setFromPrevious(n.from_previous);
      })
      .catch(() => {})
      .finally(() => alive && setLoaded(true));
    return () => {
      alive = false;
    };
  }, [sessionId]);

  const save = (value: CallNotes) => {
    setState("saving");
    api
      .saveCallNotes(sessionId, value)
      .then(() => setState("saved"))
      .catch(() => setState("error"));
  };

  const setNotes = (value: CallNotes) => {
    latest.current = value;
    setNotesState(value);
    setFromPrevious(false);
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => save(latest.current), 700);
  };

  // Leaving the page: save what is pending.
  useEffect(
    () => () => {
      if (timer.current) {
        clearTimeout(timer.current);
        void api.saveCallNotes(sessionId, latest.current).catch(() => {});
      }
    },
    [sessionId],
  );

  return { notes, setNotes, loaded, state, fromPrevious };
}
