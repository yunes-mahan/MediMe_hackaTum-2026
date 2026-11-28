import { portraitUrl } from "@/lib/portraits";
import { cn } from "@/lib/utils";

const SIZES = {
  sm: "size-10 text-sm",
  md: "size-14 text-base",
  lg: "size-20 text-xl",
  xl: "size-28 text-3xl sm:size-32",
} as const;

// Soft backgrounds for patients without a portrait, picked from the case id.
const TINTS = [
  "bg-teal-soft text-primary",
  "bg-coral-soft text-coral",
  "bg-success-soft text-success",
  "bg-warning-soft text-warning",
];

export function initials(name: string): string {
  const parts = name.split(/\s+/).filter(Boolean);
  return ((parts[0]?.[0] ?? "") + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase() || "?";
}

function tint(id: string): string {
  let h = 0;
  for (const ch of id) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return TINTS[h % TINTS.length];
}

/** The patient's illustrated portrait, or their initials on a soft colour. Decorative: the name is always next to it. */
export function PatientAvatar({
  caseId,
  name,
  size = "md",
  className,
}: {
  caseId: string;
  name: string;
  size?: keyof typeof SIZES;
  className?: string;
}) {
  const src = portraitUrl(caseId);
  const base = cn("shrink-0 rounded-full ring-1 ring-black/5", SIZES[size], className);
  if (src) {
    // eslint-disable-next-line @next/next/no-img-element -- small static WebP, already sized
    return <img src={src} alt="" className={cn(base, "object-cover")} loading="lazy" />;
  }
  return (
    <span aria-hidden className={cn(base, "grid place-items-center font-semibold", tint(caseId))}>
      {initials(name)}
    </span>
  );
}
