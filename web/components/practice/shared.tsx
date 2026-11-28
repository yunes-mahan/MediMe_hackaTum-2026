"use client";

import type { FeedbackResponse, Question } from "@/lib/api";
import { QuestionMaterial } from "@/components/questions/question-material";

const TYPE_LABEL: Record<string, string> = {
  behavioral: "Behavioral",
  technical: "Technical",
  system_design: "System design",
  case: "Case",
};

/** Set on cards that answer a prepared follow-up of a main question. */
export type FollowUp = { mainText: string; number: number };

export function QuestionHeader({
  question: q,
  index,
  followUp,
}: {
  question: Question;
  index: number;
  followUp?: FollowUp;
}) {
  if (followUp) {
    return (
      <div className="flex items-baseline gap-2">
        <span className="shrink-0 text-sm text-muted-foreground">Follow-up {followUp.number}</span>
        <h3 className="text-base font-medium">{q.text}</h3>
      </div>
    );
  }
  return (
    <>
      <div className="flex items-baseline gap-2">
        <span className="text-sm text-muted-foreground">#{index + 1}</span>
        <h3 className="text-base font-medium">{q.text}</h3>
      </div>
      {/* Follow-up cards below refer to this same image and code. */}
      <QuestionMaterial
        imageId={q.image_id}
        imageDescription={q.image_description}
        code={q.code_snippet}
        codeLanguage={q.code_language}
        className="mt-3"
      />

      <div className="mt-2 flex flex-wrap gap-2">
        <Badge>{TYPE_LABEL[q.type] ?? q.type}</Badge>
        <Badge>{q.source_level === "Company" ? "All roles here" : `From ${q.source_level}`}</Badge>
        {q.total_reports > 0 && <Badge>Reported {q.total_reports}×</Badge>}
        {q.asked_by_this_interviewer > 0 && (
          <Badge highlight>
            Asked by this interviewer {q.asked_by_this_interviewer}×
          </Badge>
        )}
        {q.borrowed_from && (
          <Badge>
            Often asked for {q.borrowed_from.role_title} at {q.borrowed_from.company}
          </Badge>
        )}
        {q.source === "real_interview" && <Badge highlight>Asked in a real interview</Badge>}
        {q.source === "web" && <Badge>From the web, unverified</Badge>}
        {q.source === "web" &&
          q.source_urls.slice(0, 2).map((url, i) => (
            <a
              key={url}
              href={url}
              target="_blank"
              rel="noopener noreferrer nofollow"
              className="text-xs text-muted-foreground underline underline-offset-2 hover:text-foreground"
            >
              Source{q.source_urls.length > 1 ? ` ${i + 1}` : ""}
            </a>
          ))}
      </div>
    </>
  );
}

export function AnswerFeedback({ feedback: f }: { feedback: FeedbackResponse }) {
  return (
    <div className="mt-4 rounded border bg-muted/50 p-4">
      <div className="flex items-baseline gap-3">
        <span className="text-2xl font-semibold">{f.overall_score}/5</span>
        <p className="text-sm">{f.summary}</p>
      </div>

      {f.strengths.length > 0 && (
        <div className="mt-3">
          <h4 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            Strengths
          </h4>
          <ul className="mt-1 list-disc pl-5 text-sm">
            {f.strengths.map((s, i) => (
              <li key={i}>{s}</li>
            ))}
          </ul>
        </div>
      )}

      {f.gaps.length > 0 && (
        <div className="mt-3">
          <h4 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            Gaps
          </h4>
          <ul className="mt-1 list-disc pl-5 text-sm">
            {f.gaps.map((g, i) => (
              <li key={i}>{g}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="mt-3">
        <h4 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          Try adding this
        </h4>
        <p className="mt-1 text-sm italic">&ldquo;{f.suggested_next_line}&rdquo;</p>
      </div>
    </div>
  );
}

function Badge({
  children,
  highlight,
}: {
  children: React.ReactNode;
  highlight?: boolean;
}) {
  const base = "inline-flex items-center rounded border px-2 py-0.5 text-xs";
  const style = highlight
    ? "border-foreground bg-foreground text-background font-medium"
    : "border-border text-muted-foreground";
  return <span className={`${base} ${style}`}>{children}</span>;
}