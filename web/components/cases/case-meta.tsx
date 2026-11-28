import {
  Ambulance,
  Baby,
  Brain,
  HeartPulse,
  Scissors,
  Stethoscope,
  Venus,
  Zap,
  type LucideIcon,
} from "lucide-react";
import type { CaseSummary, SpokenLanguage } from "@/lib/api";
import { languageName } from "@/lib/cases";
import { cn } from "@/lib/utils";

const SPECIALTY_ICONS: Record<string, LucideIcon> = {
  "innere-medizin": HeartPulse,
  chirurgie: Scissors,
  paediatrie: Baby,
  psychiatrie: Brain,
  allgemeinmedizin: Stethoscope,
  notfall: Ambulance,
  gynaekologie: Venus,
  neurologie: Zap,
};

export function SpecialtyIcon({ specialty, className }: { specialty: string; className?: string }) {
  const Icon = SPECIALTY_ICONS[specialty] ?? Stethoscope;
  return <Icon aria-hidden className={cn("size-4", className)} />;
}

/** "Paediatrics" with its icon. */
export function SpecialtyTag({ c, className }: { c: Pick<CaseSummary, "specialty">; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 text-xs font-medium text-primary", className)}>
      <SpecialtyIcon specialty={c.specialty.key} className="size-3.5" />
      {c.specialty.name_en}
    </span>
  );
}

const DIFFICULTY_LABEL = { 1: "Easy", 2: "Medium", 3: "Hard" } as const;

/** Three dots, filled up to the difficulty, with the word for screen readers and on hover. */
export function Difficulty({ level }: { level: 1 | 2 | 3 }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-xs text-muted-foreground" title={DIFFICULTY_LABEL[level]}>
      <span aria-hidden className="flex gap-0.5">
        {[1, 2, 3].map((i) => (
          <span key={i} className={cn("size-1.5 rounded-full", i <= level ? "bg-coral" : "bg-border")} />
        ))}
      </span>
      {DIFFICULTY_LABEL[level]}
    </span>
  );
}

const LEVEL: Record<SpokenLanguage["proficiency"], string> = {
  native: "native",
  fluent: "fluent",
  basic: "basic",
  poor: "very little",
};

/** One small pill per language; weak ones are marked, since they change the conversation. */
export function LanguagePills({ languages, className }: { languages: SpokenLanguage[]; className?: string }) {
  return (
    <span className={cn("flex flex-wrap gap-1", className)}>
      {languages.map((l) => {
        const weak = l.proficiency === "basic" || l.proficiency === "poor";
        return (
          <span
            key={l.code}
            className={cn(
              "rounded-full px-2 py-0.5 text-[11px] font-medium",
              weak ? "bg-warning-soft text-warning" : "bg-muted text-muted-foreground",
            )}
          >
            {languageName(l.code)} · {LEVEL[l.proficiency]}
          </span>
        );
      })}
    </span>
  );
}

/** A score from 0 to 100 as a ring; green from the pass mark on. */
export function ScoreRing({
  score,
  pass = 70,
  size = 56,
  label,
}: {
  score: number;
  pass?: number;
  size?: number;
  /** Text in the middle instead of the score, e.g. "3/8". */
  label?: string;
}) {
  const r = 16;
  const length = 2 * Math.PI * r;
  const passed = score >= pass;
  return (
    <span className="relative inline-grid shrink-0 place-items-center" style={{ width: size, height: size }}>
      <svg viewBox="0 0 40 40" className="size-full -rotate-90" aria-hidden>
        <circle cx="20" cy="20" r={r} fill="none" strokeWidth="4" className="stroke-border" />
        <circle
          cx="20"
          cy="20"
          r={r}
          fill="none"
          strokeWidth="4"
          strokeLinecap="round"
          strokeDasharray={`${(Math.max(0, Math.min(100, score)) / 100) * length} ${length}`}
          className={passed ? "stroke-success" : "stroke-warning"}
        />
      </svg>
      <span className="absolute text-sm font-semibold tabular-nums" style={{ fontSize: size / 3.6 }}>
        {label ?? score}
      </span>
    </span>
  );
}
