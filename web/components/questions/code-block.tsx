import { CODE_LANGUAGES, type CodeLanguage } from "@/lib/api";
import { cn } from "@/lib/utils";

type Props = {
  code: string;
  language: CodeLanguage | null;
  /** "stage": larger text for the live call's main stage. */
  size?: "default" | "stage";
  className?: string;
};

/**
 * Code shown with a question, read-only. The text is rendered as a React child,
 * so it is always escaped and never interpreted as markup or run.
 */
export function CodeBlock({ code, language, size = "default", className }: Props) {
  const lines = code.split("\n");
  return (
    <figure className={cn("overflow-hidden rounded-md border bg-slate-950 text-slate-100", className)}>
      <figcaption className="border-b border-white/10 px-3 py-1 text-xs text-slate-400">
        {language ? CODE_LANGUAGES[language] : "Code"}
      </figcaption>
      <pre
        className={cn(
          "overflow-x-auto py-2 font-mono leading-relaxed",
          size === "stage" ? "text-base sm:text-lg" : "text-sm",
        )}
      >
        <code>
          {lines.map((line, i) => (
            <span key={i} className="flex">
              {/* Line numbers are not part of the code: not selectable, not copied. */}
              <span aria-hidden className="w-10 shrink-0 select-none pr-3 text-right text-slate-500">
                {i + 1}
              </span>
              <span className="whitespace-pre pr-4">{line || " "}</span>
            </span>
          ))}
        </code>
      </pre>
    </figure>
  );
}
