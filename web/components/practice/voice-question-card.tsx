"use client";

import { useCallback, useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api, type Question } from "@/lib/api";
import { useDictation } from "@/lib/useDictation";
import { Button } from "@/components/ui/button";
import { ListenButton } from "@/components/audio/listen-button";
import { AnswerFeedback, QuestionHeader, type FollowUp } from "@/components/practice/shared";

type Props = {
  question: Question;
  index: number;
  roleId: string;
  projectId: string | null;
  roleTitle: string;
  companyName: string;
  interviewerPersonaPrompt: string | null;
  followUp?: FollowUp;
};

/** Voice mode: answer out loud, get feedback automatically, hear yourself back. */
export function VoiceQuestionCard({
  question: q,
  index,
  roleId,
  projectId,
  roleTitle,
  companyName,
  interviewerPersonaPrompt,
  followUp,
}: Props) {
  const [transcript, setTranscript] = useState("");
  // Segments split at pauses; more segments = more pauses mid-answer.
  const [segments, setSegments] = useState(0);
  // Read in onFinished, which runs before React re-renders with the last segment.
  const transcriptRef = useRef("");

  const feedbackMutation = useMutation({
    mutationFn: (answerText: string) =>
      api.feedbackOnText({
        question_id: q.id,
        question_text: q.text,
        main_question: followUp?.mainText ?? null,
        image_description: q.image_description,
        // Follow-ups are judged against the main question's code too.
        code_snippet: q.code_snippet,
        code_language: q.code_language,
        answer_text: answerText,
        role_id: roleId,
        role_title: roleTitle,
        company_name: companyName,
        interviewer_persona_prompt: interviewerPersonaPrompt,
        answer_mode: "voice",
      }),
  });

  const onFinal = useCallback((text: string) => {
    transcriptRef.current = transcriptRef.current
      ? `${transcriptRef.current} ${text}`
      : text;
    setTranscript(transcriptRef.current);
    setSegments((n) => n + 1);
  }, []);

  const { mutate: requestFeedback } = feedbackMutation;
  const onFinished = useCallback(() => {
    if (transcriptRef.current.trim()) requestFeedback(transcriptRef.current);
  }, [requestFeedback]);

  const dictation = useDictation({
    roleId,
    projectId,
    onFinal,
    onFinished,
    record: true,
  });

  const start = () => {
    transcriptRef.current = "";
    setTranscript("");
    setSegments(0);
    feedbackMutation.reset();
    dictation.start();
  };

  const busy =
    dictation.status === "connecting" ||
    dictation.status === "listening" ||
    dictation.status === "finishing" ||
    feedbackMutation.isPending;
  const finished = dictation.status === "idle" && (transcript || dictation.errorMsg);
  const nothingHeard =
    dictation.status === "idle" &&
    dictation.listenedMs !== null &&
    !transcript &&
    !feedbackMutation.isPending;

  return (
    <div className="rounded-lg border bg-card p-4">
      <QuestionHeader question={q} index={index} followUp={followUp} />

      <div className="mt-4 flex flex-wrap items-center gap-3">
        {dictation.status === "listening" ? (
          <Button variant="destructive" onClick={dictation.stop}>
            Done
          </Button>
        ) : (
          <Button onClick={start} disabled={busy}>
            {dictation.status === "connecting"
              ? "Connecting…"
              : dictation.status === "finishing"
                ? "Finishing…"
                : feedbackMutation.isPending
                  ? "Getting feedback…"
                  : finished
                    ? "Try again"
                    : "Answer"}
          </Button>
        )}
        {dictation.status === "listening" && (
          <span className="flex items-center gap-2 text-sm text-muted-foreground">
            <span className="inline-flex h-2 w-2 animate-pulse rounded-full bg-red-500" />
            Answer out loud, then press Done.
          </span>
        )}
        {dictation.errorMsg && (
          <span className="text-sm text-destructive">{dictation.errorMsg}</span>
        )}
      </div>

      {(transcript || dictation.interim) && (
        <p className="mt-3 rounded border bg-muted/30 p-3 text-sm">
          {transcript}
          {dictation.interim && (
            <span className="italic text-muted-foreground">
              {transcript ? " " : ""}
              {dictation.interim}
            </span>
          )}
        </p>
      )}

      {nothingHeard && (
        <p className="mt-3 text-sm text-muted-foreground">
          Nothing was transcribed. Check your microphone and try again.
        </p>
      )}

      {dictation.recordingUrl && dictation.status === "idle" && (
        <div className="mt-3 flex flex-wrap items-center gap-x-6 gap-y-2">
          {/* Local recording only: it never leaves the browser. */}
          <ListenButton
            src={dictation.recordingUrl}
            durationMs={dictation.listenedMs}
          />
          <DeliveryStats
            durationMs={dictation.listenedMs}
            words={transcript.split(/\s+/).filter(Boolean).length}
            pauses={Math.max(0, segments - 1)}
          />
        </div>
      )}

      {feedbackMutation.error && (
        <p className="mt-3 text-sm text-destructive">
          Error: {(feedbackMutation.error as Error).message}
        </p>
      )}

      {feedbackMutation.data && <AnswerFeedback feedback={feedbackMutation.data} />}
    </div>
  );
}

function DeliveryStats({
  durationMs,
  words,
  pauses,
}: {
  durationMs: number | null;
  words: number;
  pauses: number;
}) {
  if (!durationMs) return null;
  const seconds = Math.round(durationMs / 1000);
  const wpm = seconds > 0 ? Math.round((words / seconds) * 60) : 0;
  return (
    <dl className="flex flex-wrap gap-x-6 gap-y-1 text-sm">
      <Stat label="Length" value={`${Math.floor(seconds / 60)}m ${seconds % 60}s`} />
      <Stat label="Words per minute" value={String(wpm)} />
      <Stat label="Pauses" value={String(pauses)} />
    </dl>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex gap-2">
      <dt className="text-muted-foreground">{label}:</dt>
      <dd className="font-medium">{value}</dd>
    </div>
  );
}
