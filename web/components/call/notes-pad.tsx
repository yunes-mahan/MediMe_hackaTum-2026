"use client";

import { useState } from "react";
import { Plus, StickyNote, X } from "lucide-react";
import type { CallNotes } from "@/lib/api";
import { cn } from "@/lib/utils";

/**
 * The student's notes: a checklist (questions not to forget) and free text.
 * "sticky" is the yellow note shown over the call.
 */
export function NotesPad({
  notes,
  onChange,
  state,
  fromPrevious = false,
  variant = "card",
  onClose,
}: {
  notes: CallNotes;
  onChange: (notes: CallNotes) => void;
  state: "idle" | "saving" | "saved" | "error";
  fromPrevious?: boolean;
  variant?: "card" | "sticky";
  onClose?: () => void;
}) {
  const [draft, setDraft] = useState("");
  const sticky = variant === "sticky";
  const add = () => {
    const text = draft.trim();
    if (!text) return;
    onChange({ ...notes, items: [...notes.items, { text: text.slice(0, 200), done: false }] });
    setDraft("");
  };
  const done = notes.items.filter((i) => i.done).length;

  return (
    <section
      className={cn(
        "flex flex-col gap-3 text-sm",
        sticky
          ? "max-h-full w-80 max-w-[85vw] -rotate-1 rounded-md bg-[#fff3a6] p-4 text-slate-900 shadow-2xl"
          : "rounded-2xl border bg-card p-5",
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <h2 className={cn("flex items-center gap-2 font-semibold", sticky && "text-base")}>
          <StickyNote aria-hidden className={cn("size-4", sticky ? "text-amber-700" : "text-primary")} />
          My notes
          {notes.items.length > 0 && (
            <span className={cn("text-xs font-normal", sticky ? "text-slate-600" : "text-muted-foreground")}>
              {done}/{notes.items.length} done
            </span>
          )}
        </h2>
        <span className="flex items-center gap-2">
          <span className={cn("text-xs", sticky ? "text-slate-600" : "text-muted-foreground")} aria-live="polite">
            {state === "saving" ? "Saving…" : state === "saved" ? "Saved" : state === "error" ? "Not saved" : ""}
          </span>
          {onClose && (
            <button type="button" onClick={onClose} aria-label="Hide notes" className="rounded p-0.5 hover:bg-black/10">
              <X className="size-4" />
            </button>
          )}
        </span>
      </div>
      {!sticky && (
        <p className="text-muted-foreground">
          Things you do not want to forget, e.g. &ldquo;Ask about smoking&rdquo;. They show as a sticky note in the call,
          where you can tick them off.
        </p>
      )}
      {fromPrevious && (
        <p className={cn("text-xs", sticky ? "text-slate-600" : "text-muted-foreground")}>
          Open points from your last conversation with this patient.
        </p>
      )}
      <ul className="min-h-0 space-y-1 overflow-y-auto">
        {notes.items.map((item, i) => (
          <li key={i} className="group flex items-start gap-2">
            <input
              type="checkbox"
              checked={item.done}
              onChange={(e) =>
                onChange({ ...notes, items: notes.items.map((x, j) => (j === i ? { ...x, done: e.target.checked } : x)) })
              }
              className="mt-0.5 size-4 shrink-0 accent-[var(--primary)]"
              aria-label={item.text}
            />
            <span className={cn("min-w-0 flex-1 break-words", item.done && "line-through opacity-60")}>{item.text}</span>
            <button
              type="button"
              onClick={() => onChange({ ...notes, items: notes.items.filter((_, j) => j !== i) })}
              aria-label={`Remove: ${item.text}`}
              className="rounded p-0.5 opacity-0 hover:bg-black/10 focus:opacity-100 group-hover:opacity-100"
            >
              <X className="size-3.5" />
            </button>
          </li>
        ))}
      </ul>
      <div className="flex gap-2">
        <input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              add();
            }
          }}
          maxLength={200}
          placeholder="Add a point, then Enter"
          className={cn(
            "h-8 min-w-0 flex-1 rounded-md px-2",
            sticky ? "border border-amber-300 bg-white/70 placeholder:text-slate-500" : "border bg-background",
          )}
        />
        <button
          type="button"
          onClick={add}
          aria-label="Add the point"
          className={cn("grid size-8 place-items-center rounded-md", sticky ? "bg-amber-200 hover:bg-amber-300" : "bg-muted hover:bg-accent")}
        >
          <Plus className="size-4" />
        </button>
      </div>
      <textarea
        value={notes.text}
        onChange={(e) => onChange({ ...notes, text: e.target.value.slice(0, 5000) })}
        placeholder="Free notes"
        className={cn(
          "min-h-24 resize-y rounded-md p-2",
          sticky ? "border border-amber-300 bg-white/60 placeholder:text-slate-500" : "border bg-background",
        )}
      />
    </section>
  );
}
