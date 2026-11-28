import { useId } from "react";

/**
 * Two chat bubbles: interviewer and candidate in conversation.
 * Drawn in currentColor, so it follows the text colour in light and dark mode.
 * Keep in sync with app/icon.svg (the browser tab icon).
 */
export function Logo({ className = "size-6" }: { className?: string }) {
  const maskId = useId();
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true" focusable="false">
      <defs>
        {/* Cut a gap around the front bubble and punch out its dots. */}
        <mask id={maskId}>
          <rect width="32" height="32" fill="white" />
          <rect x="12" y="12" width="18" height="13" rx="4" fill="black" stroke="black" strokeWidth="3" />
          <path d="M22 25 L26 29 L26 25 Z" fill="black" stroke="black" strokeWidth="3" strokeLinejoin="round" />
        </mask>
      </defs>
      {/* Back bubble (interviewer), tail bottom-left */}
      <g mask={`url(#${maskId})`} opacity="0.45" fill="currentColor">
        <rect x="2" y="3" width="18" height="13" rx="4" />
        <path d="M6 16 L6 20 L10 16 Z" />
      </g>
      {/* Front bubble (candidate), tail bottom-right, with typing dots */}
      <g fill="currentColor">
        <path
          fillRule="evenodd"
          d="M16 12h10a4 4 0 0 1 4 4v5a4 4 0 0 1-4 4v4l-4-4h-6a4 4 0 0 1-4-4v-5a4 4 0 0 1 4-4Z
             M16.2 18.5a1.3 1.3 0 1 0 2.6 0a1.3 1.3 0 1 0-2.6 0Z
             M19.7 18.5a1.3 1.3 0 1 0 2.6 0a1.3 1.3 0 1 0-2.6 0Z
             M23.2 18.5a1.3 1.3 0 1 0 2.6 0a1.3 1.3 0 1 0-2.6 0Z"
        />
      </g>
    </svg>
  );
}
