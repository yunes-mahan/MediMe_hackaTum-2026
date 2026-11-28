"use client";

import { useState } from "react";
import { StarIcon } from "lucide-react";
import { cn } from "@/lib/utils";

const SCALE = [1, 2, 3, 4, 5] as const;

/** Read-only stars, e.g. "4 of 5 stars". */
export function Stars({ value, className }: { value: number; className?: string }) {
  return (
    <span role="img" aria-label={`${value} of 5 stars`} className={cn("inline-flex gap-0.5", className)}>
      {SCALE.map((n) => (
        <StarIcon
          key={n}
          aria-hidden
          className={cn("size-4", n <= value ? "fill-amber-400 text-amber-400" : "text-muted-foreground/40")}
        />
      ))}
    </span>
  );
}

/** Star picker built on native radio buttons: arrow keys and screen readers work as for any radio group. */
export function StarPicker({
  value,
  onChange,
  disabled,
}: {
  value: number | null;
  onChange: (value: number) => void;
  disabled?: boolean;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const shown = hover ?? value ?? 0;

  return (
    <fieldset disabled={disabled} className="space-y-1">
      <legend className="font-medium">Overall rating</legend>
      <div className="flex items-center gap-3">
        <div className="flex" onMouseLeave={() => setHover(null)}>
          {SCALE.map((n) => (
            <label
              key={n}
              onMouseEnter={() => setHover(n)}
              className="cursor-pointer rounded p-0.5 has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-ring"
            >
              <input
                type="radio"
                name="overall-rating"
                value={n}
                checked={value === n}
                onChange={() => onChange(n)}
                className="sr-only"
              />
              <span className="sr-only">{`${n} of 5 stars`}</span>
              <StarIcon
                aria-hidden
                className={cn(
                  "size-7 transition-colors",
                  n <= shown ? "fill-amber-400 text-amber-400" : "text-muted-foreground/50",
                )}
              />
            </label>
          ))}
        </div>
        <span className="text-xs text-muted-foreground">{value ? `${value} of 5` : "Pick 1 to 5 stars"}</span>
      </div>
    </fieldset>
  );
}
