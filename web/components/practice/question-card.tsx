"use client";

import { useCallback, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api, type Question } from "@/lib/api";
import { useDictation } from "@/lib/useDictation";
import { Button } from "@/components/ui/button";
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

/** Text mode: type and/or dictate, then ask for feedback. */
export function QuestionCard({
  question: q,
  index,
  roleId,
  projectId,
  roleTitle,
  companyName,
  interviewerPersonaPrompt,
  followUp,
}: Props) {
  const [answer, setAnswer] = useState("");

  // Each spoken segment is appended to whatever is already typed.
  const appendSpoken = useCallback((text: string) => {
    setAnswer((prev) => (prev.trim() ? `${prev.trimEnd()} ${text}` : text));
  }, []);
  const dictation = useDictation({ roleId, projectId, onFinal: appendSpoken });
  const isDictating =
    dictation.status === "connecting" ||
    dictation.status === "listening" ||
    dictation.status === "finishing";

  const feedbackMutation = useMutation({
    mutationFn: () =>
      api.feedbackOnText({
        question_id: q.id,
        question_text: q.text,
        main_question: followUp?.mainText ?? null,
        image_description: q.image_description,
        // Follow-ups are judged against the main question's code too.
        code_snippet: q.code_snippet,
        code_language: q.code_language,
        answer_text: answer,
        role_id: roleId,
        role_title: roleTitle,
        company_name: companyName,
        interviewer_persona_prompt: interviewerPersonaPrompt,
      }),
  });

  const canSubmit =
    answer.trim().length > 0 && !feedbackMutation.isPending && !isDictating;

  return (
    <div className="rounded-lg border bg-card p-4">
      <QuestionHeader question={q} index={index} followUp={followUp} />

      <textarea
        value={answer}
        onChange={(e) => setAnswer(e.target.value)}
        placeholder="Type your answer, or press Speak and answer out loud…"
        className="mt-4 min-h-[100px] w-full resize-y rounded border bg-background p-3 text-sm"
      />
      {dictation.interim && (
        <p className="mt-1 text-sm italic text-muted-foreground">
          {dictation.interim}
        </p>
      )}

      <div className="mt-3 flex items-center justify-between gap-2">
        <div className="flex items-center gap-3">
          {dictation.status === "listening" ? (
            <Button variant="destructive" onClick={dictation.stop}>
              Stop
            </Button>
          ) : (
            <Button
              variant="outline"
              onClick={dictation.start}
              disabled={isDictating}
            >
              {dictation.status === "connecting"
                ? "Connecting…"
                : dictation.status === "finishing"
                  ? "Finishing…"
                  : "Speak"}
            </Button>
          )}
          {dictation.status === "listening" && (
            <span className="flex items-center gap-2 text-xs text-muted-foreground">
              <span className="inline-flex h-2 w-2 animate-pulse rounded-full bg-red-500" />
              Listening. Text appears after each pause.
            </span>
          )}
          {dictation.errorMsg && (
            <span className="text-xs text-destructive">{dictation.errorMsg}</span>
          )}
        </div>
        <Button
          disabled={!canSubmit}
          onClick={() => feedbackMutation.mutate()}
        >
          {feedbackMutation.isPending ? "Getting feedback…" : "Get feedback"}
        </Button>
      </div>

      {feedbackMutation.error && (
        <p className="mt-3 text-sm text-destructive">
          Error: {(feedbackMutation.error as Error).message}
        </p>
      )}

      {feedbackMutation.data && (
        <AnswerFeedback feedback={feedbackMutation.data} />
      )}
    </div>
  );
}
