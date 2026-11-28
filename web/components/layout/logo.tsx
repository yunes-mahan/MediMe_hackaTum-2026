/* eslint-disable @next/next/no-img-element -- small static brand image */

/** The MediMe mark: a heart that ends in a stethoscope (from the brand image). */
export function Logo({ className = "size-7" }: { className?: string }) {
  return <img src="/brand/medime-mark.png" alt="" className={className} />;
}

/** Mark and name, as in the brand image: "Medi" in navy, "Me" in teal. */
export function Wordmark({ compact = false }: { compact?: boolean }) {
  return (
    <span className="flex items-center gap-1.5">
      <Logo className="size-8" />
      <span className={compact ? "sr-only" : "hidden text-lg font-bold tracking-tight sm:inline"}>
        <span className="text-[#0b3a78] dark:text-[#8db8ff]">Medi</span>
        <span className="text-[#12b3b8]">Me</span>
      </span>
    </span>
  );
}
