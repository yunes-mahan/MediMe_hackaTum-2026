"use client";

import { useCallback, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Mic, MessageSquareQuote, Square, X } from "lucide-react";
import { api, type Scenario, type ScenarioFeedback } from "@/lib/api";
import { useDictation } from "@/lib/useDictation";
import { Button } from "@/components/ui/button";
import { errorText } from "@/components/auth/auth-form";
import { PatientAvatar } from "@/components/cases/patient-avatar";

const COPY = {
  de: {
    title: "Vorher üben",
    lead: "Einzelne Momente aus dem Gespräch. Antworten Sie schriftlich oder sprechen Sie.",
    placeholder: "Was sagen Sie? Tippen Sie oder drücken Sie Sprechen.",
    speak: "Sprechen",
    stop: "Stopp",
    feedback: "Feedback holen",
    grading: "Wird bewertet…",
    rating: "Bewertung",
    better: "So könnten Sie es sagen",
    again: "Noch einmal",
  },
  en: {
    title: "Practise first",
    lead: "Single moments of the conversation. Answer in writing or speak.",
    placeholder: "What do you say? Type, or press Speak.",
    speak: "Speak",
    stop: "Stop",
    feedback: "Get feedback",
    grading: "Grading…",
    rating: "Rating",
    better: "You could say",
    again: "Try again",
  },
} as const;

/** Practice scenarios of a case: the patient says X, how do you respond? */
export function ScenarioPractice({
  caseId,
  patientName,
  language,
}: {
  caseId: string;
  patientName: string;
  language: "de" | "en";
}) {
  const scenarios = useQuery({ queryKey: ["case-scenarios", caseId], queryFn: () => api.caseScenarios(caseId) });
  const t = COPY[language];
  if (!scenarios.data?.length) return null;
  return (
    <section lang={language}>
      <h2 className="flex items-center gap-2 text-lg font-semibold">
        <MessageSquareQuote aria-hidden className="size-5 text-primary" />
        {t.title}
      </h2>
      <p className="mt-1 text-sm text-muted-foreground">{t.lead}</p>
      <ul className="mt-3 space-y-3">
        {scenarios.data.map((s) => (
          <li key={s.id}>
            <ScenarioCard caseId={caseId} patientName={patientName} scenario={s} language={language} />
          </li>
        ))}
      </ul>
    </section>
  );
}

function ScenarioCard({
  caseId,
  patientName,
  scenario,
  language,
}: {
  caseId: string;
  patientName: string;
  scenario: Scenario;
  language: "de" | "en";
}) {
  const t = COPY[language];
  const [answer, setAnswer] = useState("");
  const appendSpoken = useCallback((text: string) => setAnswer((prev) => (prev.trim() ? `${prev.trimEnd()} ${text}` : text)), []);
  const dictation = useDictation({ caseId, onFinal: appendSpoken });
  const busy = dictation.status === "connecting" || dictation.status === "listening" || dictation.status === "finishing";
  const queryClient = useQueryClient();
  const grade = useMutation({
    mutationFn: () => api.scenarioFeedback(caseId, scenario.id, answer.trim()),
    // Kept in the history.
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["practice-attempts"] }),
  });

  return (
    <div className="rounded-2xl border bg-card p-4">
      <p className="text-sm italic text-muted-foreground">{scenario.situation}</p>
      <div className="mt-3 flex items-end gap-2">
        <PatientAvatar caseId={caseId} name={patientName} size="sm" />
        <p className="rounded-2xl rounded-bl-sm bg-coral-soft px-4 py-2.5 font-medium">{scenario.patient_says}</p>
      </div>
      {grade.data ? (
        <Result data={grade.data} answer={answer} language={language} onAgain={() => grade.reset()} />
      ) : (
        <>
          <textarea
            value={answer}
            onChange={(e) => setAnswer(e.target.value)}
            placeholder={t.placeholder}
            className="mt-3 min-h-20 w-full resize-y rounded-2xl rounded-br-sm border border-primary/30 bg-teal-soft/40 p-3 text-sm outline-none focus:border-primary focus:ring-3 focus:ring-ring/30"
          />
          {dictation.interim && <p className="mt-1 text-sm italic text-muted-foreground">{dictation.interim}</p>}
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
            {dictation.status === "listening" ? (
              <Button variant="destructive" size="sm" onClick={dictation.stop}>
                <Square aria-hidden className="size-3.5" />
                {t.stop}
              </Button>
            ) : (
              <Button variant="outline" size="sm" onClick={dictation.start} disabled={busy}>
                <Mic aria-hidden className="size-3.5" />
                {t.speak}
              </Button>
            )}
            <Button size="sm" disabled={answer.trim().length < 3 || busy || grade.isPending} onClick={() => grade.mutate()}>
              {grade.isPending ? t.grading : t.feedback}
            </Button>
          </div>
          {dictation.errorMsg && <p className="mt-1 text-xs text-destructive">{dictation.errorMsg}</p>}
          {grade.error && <p className="mt-2 text-sm text-destructive">{errorText(grade.error)}</p>}
        </>
      )}
    </div>
  );
}

function Result({
  data,
  answer,
  language,
  onAgain,
}: {
  data: ScenarioFeedback;
  answer: string;
  language: "de" | "en";
  onAgain: () => void;
}) {
  const t = COPY[language];
  return (
    <div className="mt-3 space-y-3 text-sm">
      <p className="ml-auto max-w-[90%] rounded-2xl rounded-br-sm bg-teal-soft px-4 py-2.5">{answer}</p>
      <p>
        <span className="font-medium">
          {t.rating}: {data.rating}/5.
        </span>{" "}
        {data.comment}
      </p>
      <ul className="space-y-1">
        {data.points_met.map((p) => (
          <li key={`met-${p}`} className="flex gap-2">
            <Check aria-hidden className="mt-0.5 size-4 shrink-0 text-success" />
            {p}
          </li>
        ))}
        {[...data.points_missed, ...data.pitfalls_hit].map((p) => (
          <li key={`miss-${p}`} className="flex gap-2">
            <X aria-hidden className="mt-0.5 size-4 shrink-0 text-destructive" />
            {p}
          </li>
        ))}
      </ul>
      <p>
        <span className="font-medium">{t.better}: </span>&ldquo;{data.better_response}&rdquo;
      </p>
      <Button variant="outline" size="sm" onClick={onAgain}>
        {t.again}
      </Button>
    </div>
  );
}
