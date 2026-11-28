"use client";

import { useState } from "react";
import { X } from "lucide-react";
import { skillKey } from "@/lib/skills";

/** Type a skill and press Enter (or comma) to add it as a chip. */
export function SkillsInput({
  id,
  value,
  onChange,
  max = 20,
  placeholder = "e.g. Python, Azure, Kafka",
}: {
  id: string;
  value: string[];
  onChange: (skills: string[]) => void;
  max?: number;
  placeholder?: string;
}) {
  const [draft, setDraft] = useState("");

  const add = (raw: string) => {
    const next = [...value];
    for (const part of raw.split(",")) {
      const skill = part.split(/\s+/).filter(Boolean).join(" ").slice(0, 60);
      if (skill && !next.some((s) => skillKey(s) === skillKey(skill)) && next.length < max) {
        next.push(skill);
      }
    }
    onChange(next);
    setDraft("");
  };

  return (
    <div className="flex flex-wrap items-center gap-1.5 rounded border bg-background p-1.5 focus-within:ring-2 focus-within:ring-ring/50">
      {value.map((skill) => (
        <span key={skill} className="flex items-center gap-1 rounded-full bg-muted px-2.5 py-0.5 text-sm">
          {skill}
          <button
            type="button"
            aria-label={`Remove ${skill}`}
            onClick={() => onChange(value.filter((s) => s !== skill))}
            className="text-muted-foreground hover:text-foreground"
          >
            <X className="size-3.5" />
          </button>
        </span>
      ))}
      <input
        id={id}
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        onKeyDown={(e) => {
          if ((e.key === "Enter" || e.key === ",") && draft.trim()) {
            e.preventDefault();
            add(draft);
          } else if (e.key === "Backspace" && !draft && value.length) {
            onChange(value.slice(0, -1));
          }
        }}
        onBlur={() => draft.trim() && add(draft)}
        onPaste={(e) => {
          const text = e.clipboardData.getData("text");
          if (text.includes(",")) {
            e.preventDefault();
            add(text);
          }
        }}
        placeholder={value.length ? "" : placeholder}
        disabled={value.length >= max}
        className="min-w-32 flex-1 bg-transparent px-1 py-1 text-sm outline-none"
      />
    </div>
  );
}
