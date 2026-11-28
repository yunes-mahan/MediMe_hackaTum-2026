import Link from "next/link";

/** Grid for company/role pickers: every row as tall as its tallest card. */
export const pickGridClass = "grid auto-rows-fr gap-3";

/** A company or role to pick. Same size and shape as the "Add …" card next to it. */
export function PickCard({
  href,
  title,
  subtitle,
}: {
  href: string;
  title: string;
  subtitle?: string | null;
}) {
  return (
    <Link
      href={href}
      className="flex h-full min-h-24 flex-col rounded-xl border bg-card p-4 transition-colors hover:border-foreground hover:bg-accent focus-visible:outline-2 focus-visible:outline-offset-2"
    >
      <span className="font-medium">{title}</span>
      {subtitle && (
        <span className="mt-1 line-clamp-2 text-sm text-muted-foreground">{subtitle}</span>
      )}
    </Link>
  );
}
