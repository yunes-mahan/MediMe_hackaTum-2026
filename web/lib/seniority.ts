import type { Seniority } from "@/lib/api";

const LABELS: Record<Seniority, string> = {
  Intern: "Intern",
  Junior: "Junior",
  Mid: "Mid-level",
  Senior: "Senior",
  Lead: "Lead",
  Principal: "Principal",
};

/** "Mid" -> "Mid-level"; unknown values are shown as stored. */
export function seniorityLabel(value: string | null | undefined): string | null {
  if (!value) return null;
  return LABELS[value as Seniority] ?? value;
}
