/**
 * Ordered transcript built from Realtime API conversation items.
 *
 * The candidate's transcription arrives asynchronously, often after the
 * interviewer has started the next turn. Lines are therefore keyed by the
 * Realtime `item_id` and positioned by the server's `previous_item_id`,
 * not by arrival order.
 */

export type Speaker = "user" | "assistant";

export type TranscriptLine = {
  /** Realtime conversation item id. */
  id: string;
  role: Speaker;
  text: string;
  /** True once the final text for this turn has arrived. */
  done: boolean;
  /** Interviewer was cut off by the candidate partway through speaking. */
  interrupted: boolean;
  /** Milliseconds since the call connected. Null until known. */
  startedAtMs: number | null;
  endedAtMs: number | null;
};

export function emptyLine(id: string, role: Speaker): TranscriptLine {
  return {
    id,
    role,
    text: "",
    done: false,
    interrupted: false,
    startedAtMs: null,
    endedAtMs: null,
  };
}

/**
 * Put a line directly after `previousId`.
 * - previousId null: the item is first in the conversation.
 * - previousId unknown (e.g. a skipped tool-call item): append at the end.
 * If the line already exists it is moved, keeping its text and timing.
 */
export function placeLine(
  lines: TranscriptLine[],
  line: TranscriptLine,
  previousId: string | null,
): TranscriptLine[] {
  const existing = lines.find((l) => l.id === line.id);
  const merged = existing ? { ...line, ...stripNulls(existing) } : line;
  const rest = lines.filter((l) => l.id !== line.id);

  if (previousId === null) return [merged, ...rest];
  const idx = rest.findIndex((l) => l.id === previousId);
  if (idx === -1) return [...rest, merged];
  return [...rest.slice(0, idx + 1), merged, ...rest.slice(idx + 1)];
}

/** Update a line by id, creating it at the end if we haven't seen it yet. */
export function patchLine(
  lines: TranscriptLine[],
  id: string,
  role: Speaker,
  patch: Partial<Omit<TranscriptLine, "id" | "role">>,
): TranscriptLine[] {
  const idx = lines.findIndex((l) => l.id === id);
  if (idx === -1) return [...lines, { ...emptyLine(id, role), ...patch }];
  const copy = [...lines];
  copy[idx] = { ...copy[idx], ...patch };
  return copy;
}

/** Append streamed text to a line. */
export function appendText(
  lines: TranscriptLine[],
  id: string,
  role: Speaker,
  delta: string,
): TranscriptLine[] {
  const existing = lines.find((l) => l.id === id);
  return patchLine(lines, id, role, { text: (existing?.text ?? "") + delta });
}

/** Drop a line, e.g. an interviewer reply cancelled before any audio played. */
export function removeLine(
  lines: TranscriptLine[],
  id: string,
): TranscriptLine[] {
  return lines.filter((l) => l.id !== id);
}

function stripNulls(line: TranscriptLine): Partial<TranscriptLine> {
  return Object.fromEntries(
    Object.entries(line).filter(([, v]) => v !== null && v !== ""),
  ) as Partial<TranscriptLine>;
}
