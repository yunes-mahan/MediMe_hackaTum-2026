"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Loader2, Mic, Square } from "lucide-react";
import { api, ApiError, type ExtractionDraft } from "@/lib/api";
import { useDictation } from "@/lib/useDictation";
import { Button } from "@/components/ui/button";

const MAX_MINUTES = 20;

function clock(seconds: number): string {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

/**
 * Speak what you remember from an interview. The speech becomes text while you
 * speak (the audio goes only to the transcription service, nothing is stored);
 * after Stop the text can be checked and analyzed like pasted notes.
 */
export function VoiceNotes({ onDraft }: { onDraft: (draft: ExtractionDraft, source: string) => Promise<void> }) {
  const [transcript, setTranscript] = useState("");
  const [showText, setShowText] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const append = useCallback((text: string) => setTranscript((t) => (t ? `${t} ${text}` : text)), []);
  const dictation = useDictation({ roleId: null, projectId: null, onFinal: append });
  const listening = dictation.status === "listening";
  const busy = dictation.status === "connecting" || dictation.status === "finishing";

  // Timer while listening; stops by itself after MAX_MINUTES. The ref keeps the
  // effect from restarting on every render (the hook returns a new object each time).
  const stopRef = useRef(dictation.stop);
  useEffect(() => {
    stopRef.current = dictation.stop;
  }, [dictation.stop]);
  useEffect(() => {
    if (!listening) return;
    const started = Date.now();
    const timer = setInterval(() => {
      const elapsed = Math.floor((Date.now() - started) / 1000);
      setSeconds(elapsed);
      if (elapsed >= MAX_MINUTES * 60) stopRef.current();
    }, 1000);
    return () => clearInterval(timer);
  }, [listening]);

  const analyze = useMutation({
    mutationFn: (text: string) => api.extractContributionText(text),
    onSuccess: (draft) => onDraft(draft, "your recording"),
  });
  const analyzeError =
    analyze.error instanceof ApiError
      ? ((analyze.error.body as { detail?: unknown })?.detail as string | undefined) ?? analyze.error.message
      : analyze.error?.message;
  const hasText = transcript.trim().length >= 20;

  return (
    <div className="mt-3 space-y-3 rounded-lg border bg-muted/30 p-4 text-sm">
      {!listening && !busy && !transcript && (
        <p className="text-muted-foreground">
          Say what you remember: the company, the role, the questions in the order they came, and anything worth
          knowing. Up to {MAX_MINUTES} minutes. Your voice is not stored.
        </p>
      )}

      <div className="flex flex-wrap items-center gap-3">
        {listening || busy ? (
          <Button type="button" variant="destructive" onClick={dictation.stop} disabled={!listening}>
            {busy ? <Loader2 className="animate-spin" /> : <Square />}
            {dictation.status === "connecting" ? "Starting…" : dictation.status === "finishing" ? "Finishing…" : "Stop"}
          </Button>
        ) : (
          <Button
            type="button"
            onClick={() => {
              setSeconds(0);
              void dictation.start();
            }}
          >
            <Mic />
            {transcript ? "Record more" : "Start recording"}
          </Button>
        )}
        {listening && (
          <span className="flex items-center gap-2 tabular-nums" role="status">
            <span className="size-2 animate-pulse rounded-full bg-destructive" aria-hidden />
            Listening {clock(seconds)}
          </span>
        )}
        {listening && dictation.interim && (
          <span className="max-w-md truncate text-muted-foreground" aria-live="polite">
            {dictation.interim}
          </span>
        )}
      </div>
      {dictation.errorMsg && <p className="text-destructive">{dictation.errorMsg}</p>}

      {!listening && !busy && transcript && (
        <div className="space-y-3 border-t pt-3">
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="outline" onClick={() => setShowText((s) => !s)} aria-expanded={showText}>
              {showText ? "Hide transcript" : "Show transcript"}
            </Button>
            <Button type="button" disabled={!hasText || analyze.isPending} onClick={() => analyze.mutate(transcript)}>
              {analyze.isPending && <Loader2 className="animate-spin" />}
              {analyze.isPending ? "Reading your notes…" : "Analyze and add questions"}
            </Button>
            <Button
              type="button"
              variant="ghost"
              disabled={analyze.isPending}
              onClick={() => {
                setTranscript("");
                setShowText(false);
                analyze.reset();
              }}
            >
              Discard
            </Button>
          </div>
          {showText && (
            <textarea
              aria-label="Transcript"
              value={transcript}
              onChange={(e) => setTranscript(e.target.value)}
              rows={8}
              maxLength={60000}
              className="w-full resize-y rounded border bg-background p-3"
            />
          )}
          {!hasText && <p className="text-muted-foreground">Too little was understood. Record a bit more.</p>}
          {analyze.isPending && <p className="text-muted-foreground">This takes about half a minute.</p>}
          {analyzeError && <p className="text-destructive">{analyzeError}</p>}
        </div>
      )}
    </div>
  );
}
