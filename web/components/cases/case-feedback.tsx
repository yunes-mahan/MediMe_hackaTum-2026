"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, CircleDashed, Minus, X } from "lucide-react";
import { api, ApiError, type CaseFeedback as Feedback, type ChecklistRating } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { errorText } from "@/components/auth/auth-form";
import { ScoreRing } from "@/components/cases/case-meta";

const COPY = {
  en: {
    get: "Get feedback",
    grading: "Reading the conversation…",
    takes: "This takes about 20 to 40 seconds.",
    passed: "Done",
    notYet: "Not done yet",
    passHint: (n: number) => `${n} or more marks the patient as done.`,
    checklist: "Checklist",
    facts: "Key facts",
    strengths: "What went well",
    improve: "Try next time",
    instead: "Instead",
    solution: "Show the solution",
    hide: "Hide the solution",
    diagnosis: "Diagnosis",
    management: "Management",
    steps: "Communication steps",
    elicited: "elicited",
    missing: "not elicited",
    notApplicable: "Did not come up in this conversation; not counted.",
  },
  de: {
    get: "Feedback holen",
    grading: "Das Gespräch wird ausgewertet…",
    takes: "Das dauert etwa 20 bis 40 Sekunden.",
    passed: "Geschafft",
    notYet: "Noch nicht geschafft",
    passHint: (n: number) => `Ab ${n} Punkten gilt der Patient als geschafft.`,
    checklist: "Checkliste",
    facts: "Wichtige Fakten",
    strengths: "Das lief gut",
    improve: "Nächstes Mal",
    instead: "Stattdessen",
    solution: "Lösung zeigen",
    hide: "Lösung ausblenden",
    diagnosis: "Diagnose",
    management: "Vorgehen",
    steps: "Gesprächsschritte",
    elicited: "erfragt",
    missing: "nicht erfragt",
    notApplicable: "Kam in diesem Gespräch nicht vor; zählt nicht.",
  },
} as const;

const RATING_ICON: Record<ChecklistRating, React.ReactNode> = {
  met: <Check aria-label="met" className="size-4 text-success" />,
  partly: <CircleDashed aria-label="partly" className="size-4 text-warning" />,
  missed: <X aria-label="missed" className="size-4 text-destructive" />,
  not_applicable: <Minus aria-label="did not come up" className="size-4 text-muted-foreground" />,
};

/** Feedback on a patient conversation: fetched if it exists, created on request. */
export function CaseFeedback({
  sessionId,
  language = "en",
  initial,
}: {
  sessionId: string;
  language?: "de" | "en";
  /** Already loaded (a tutor's review): shown as is, nothing is fetched. */
  initial?: Feedback;
}) {
  const queryClient = useQueryClient();
  const existing = useQuery({
    queryKey: ["case-feedback", sessionId],
    queryFn: () => api.caseFeedback(sessionId),
    retry: false,
    enabled: !initial,
  });
  const create = useMutation({
    mutationFn: () => api.createCaseFeedback(sessionId),
    onSuccess: (data) => {
      queryClient.setQueryData(["case-feedback", sessionId], data);
      void queryClient.invalidateQueries({ queryKey: ["case-progress"] });
      void queryClient.invalidateQueries({ queryKey: ["my-patient-sessions"] });
    },
  });
  const t = COPY[language];
  const data = initial ?? existing.data ?? create.data;
  if (data) return <FeedbackView data={data} />;
  if (existing.isLoading) return null;
  const noneYet = existing.error instanceof ApiError && existing.error.status === 404;
  if (existing.error && !noneYet) return <p className="text-sm text-destructive">{errorText(existing.error)}</p>;

  return (
    <div className="rounded-2xl border bg-card p-5 text-sm">
      <div className="flex flex-wrap items-center gap-3">
        <Button onClick={() => create.mutate()} disabled={create.isPending}>
          {create.isPending ? t.grading : t.get}
        </Button>
        {create.isPending && <span className="text-muted-foreground">{t.takes}</span>}
      </div>
      {create.error && <p className="mt-2 text-destructive">{errorText(create.error)}</p>}
    </div>
  );
}

function FeedbackView({ data }: { data: Feedback }) {
  const t = COPY[data.language];
  const [showSolution, setShowSolution] = useState(false);
  return (
    <div className="space-y-6" lang={data.language}>
      <div className="flex flex-wrap items-center gap-4 rounded-2xl border bg-card p-5">
        <ScoreRing score={data.score} pass={data.pass_score} size={76} />
        <div className="min-w-0 flex-1">
          <p className="font-semibold">{data.passed ? t.passed : t.notYet}</p>
          <p className="text-sm text-muted-foreground">
            {t.checklist} {data.checklist_score} · {t.facts} {data.key_facts_score} · {t.passHint(data.pass_score)}
          </p>
        </div>
      </div>

      <p>{data.summary}</p>

      {data.strengths.length > 0 && (
        <section>
          <h2 className="font-semibold">{t.strengths}</h2>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
            {data.strengths.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ul>
        </section>
      )}

      {data.improvements.length > 0 && (
        <section>
          <h2 className="font-semibold">{t.improve}</h2>
          <ul className="mt-2 space-y-3 text-sm">
            {data.improvements.map((i) => (
              <li key={i.moment} className="rounded-xl border bg-card p-3">
                <p>{i.moment}</p>
                <p className="mt-1">
                  <span className="font-medium">{t.instead}: </span>
                  {i.instead}
                </p>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section>
        <h2 className="font-semibold">{t.checklist}</h2>
        <ul className="mt-2 divide-y rounded-xl border bg-card text-sm">
          {data.checklist.map((item) => (
            <li key={item.id} className="flex gap-3 p-3">
              <span className="mt-0.5 shrink-0">{RATING_ICON[item.rating]}</span>
              <div className="min-w-0">
                <p className={item.rating === "not_applicable" ? "font-medium text-muted-foreground" : "font-medium"}>{item.text}</p>
                {item.rating === "not_applicable" && <p className="text-xs text-muted-foreground">{t.notApplicable}</p>}
                {item.comment && <p className="text-muted-foreground">{item.comment}</p>}
                {item.evidence && <p className="mt-1 italic text-muted-foreground">&ldquo;{item.evidence}&rdquo;</p>}
              </div>
            </li>
          ))}
        </ul>
      </section>

      <section>
        <h2 className="font-semibold">{t.facts}</h2>
        <ul className="mt-2 space-y-1 text-sm">
          {data.key_facts.map((f) => (
            <li key={f.text} className="flex gap-2">
              <span className="mt-0.5 shrink-0">{f.elicited ? RATING_ICON.met : RATING_ICON.missed}</span>
              <span>
                {f.text} <span className="text-muted-foreground">({f.elicited ? t.elicited : t.missing})</span>
              </span>
            </li>
          ))}
        </ul>
      </section>

      <section>
        <Button variant="outline" size="sm" onClick={() => setShowSolution((v) => !v)}>
          {showSolution ? t.hide : t.solution}
        </Button>
        {showSolution && (
          <dl className="mt-3 space-y-2 rounded-xl border bg-card p-4 text-sm">
            <dt className="font-medium">{t.diagnosis}</dt>
            <dd>{data.solution.diagnosis}</dd>
            <dt className="font-medium">{t.management}</dt>
            <dd>{data.solution.management}</dd>
            <dt className="font-medium">{t.steps}</dt>
            <dd>{data.solution.communication_steps.join(" · ")}</dd>
          </dl>
        )}
      </section>
    </div>
  );
}
