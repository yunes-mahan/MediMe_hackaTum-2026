"use client";

import type {
  DeliveryMetrics,
  FollowUpFeedback,
  InterviewFeedbackResponse,
  QuestionFeedback,
  SectionFeedback,
} from "@/lib/api";
import { QuestionMaterial } from "@/components/questions/question-material";

export function FeedbackPanel({ data }: { data: InterviewFeedbackResponse }) {
  const f = data.feedback;

  return (
    <div className="space-y-4">
      <section className="rounded-lg border bg-card p-4">
        <div className="flex items-baseline gap-3">
          <span className="text-3xl font-semibold">{f.overall_score}/5</span>
          <p className="text-sm">{f.summary}</p>
        </div>
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          <BulletList title="Strengths" items={f.strengths} />
          <BulletList title="Improve next time" items={f.improvements} />
        </div>
      </section>

      <Section title="Introduction" section={f.introduction} />

      <section className="space-y-3">
        <Heading>Main questions</Heading>
        {f.questions
          .filter((q) => q.asked)
          .map((q) => (
            <QuestionBlock key={q.question_id} q={q} />
          ))}
        {/* Timed interviews prepare more questions than fit; unreached ones are not a result. */}
        <NotReached count={f.questions.filter((q) => !q.asked).length} />
      </section>

      <section className="rounded-lg border bg-card p-4">
        <div className="flex items-baseline justify-between gap-3">
          <Heading>Delivery</Heading>
          <Score value={f.delivery.score} />
        </div>
        <Metrics m={data.metrics} />
        <BulletList items={f.delivery.observations} />
      </section>

      <Section title="Your questions" section={f.candidate_questions} />
    </div>
  );
}

function QuestionBlock({ q }: { q: QuestionFeedback }) {
  return (
    <div className="rounded-lg border bg-card p-4">
      <div className="flex items-baseline gap-2">
        <span className="text-sm text-muted-foreground">#{q.position}</span>
        <h3 className="flex-1 text-base font-medium">{q.question_text}</h3>
      </div>
      {q.original_text && (
        <details className="mt-1 pl-6 text-sm text-muted-foreground">
          <summary className="cursor-pointer">Show original</summary>
          <p className="mt-1">{q.original_text}</p>
        </details>
      )}
      {/* Older feedback has no per-follow-up grades: at least list what was prepared. */}
      {q.follow_ups.length > 0 && q.follow_up_feedback.length === 0 && (
        <ol className="mt-1 list-inside list-decimal pl-6 text-sm text-muted-foreground">
          {q.follow_ups.map((f, i) => (
            <li key={i}>{f}</li>
          ))}
        </ol>
      )}
      <QuestionMaterial
        imageId={q.image_id}
        imageDescription={q.image_description}
        code={q.code_snippet}
        codeLanguage={q.code_language}
        className="mt-3"
      />

      {!q.asked ? (
        <p className="mt-2 text-sm text-muted-foreground">
          This question was not reached in the interview.
        </p>
      ) : (
        <>
          <div className="mt-2 flex flex-wrap gap-2 text-xs">
            <Pill label="Relevance" value={q.relevance} />
            <Pill label="Quality" value={q.quality} />
          </div>
          {q.answer_summary && (
            <p className="mt-3 text-sm text-muted-foreground">
              {q.answer_summary}
            </p>
          )}
          <div className="mt-3 grid gap-4 md:grid-cols-2">
            <BulletList title="Strengths" items={q.strengths} />
            <BulletList title="Gaps" items={q.gaps} />
          </div>
          {q.better_answer_hint && (
            <div className="mt-3">
              <Heading>Try next time</Heading>
              <p className="mt-1 text-sm italic">
                &ldquo;{q.better_answer_hint}&rdquo;
              </p>
            </div>
          )}
          {q.follow_up_feedback.length > 0 && (
            <FollowUps texts={q.follow_ups} feedback={q.follow_up_feedback} />
          )}
        </>
      )}
    </div>
  );
}

/** Each prepared follow-up with its own grade, under the main question. */
function FollowUps({ texts, feedback }: { texts: string[]; feedback: FollowUpFeedback[] }) {
  return (
    <div className="mt-4 border-t pt-3">
      <Heading>Follow-ups</Heading>
      <ol className="mt-2 space-y-3">
        {feedback.map((f) => (
          <li key={f.number} className="border-l-2 pl-3">
            <div className="flex flex-wrap items-baseline gap-2">
              <span className="text-sm text-muted-foreground">{f.number}.</span>
              <span className="flex-1 text-sm font-medium">{texts[f.number - 1]}</span>
              {f.asked ? (
                <span className="text-xs">
                  <Pill label="Score" value={f.score} />
                </span>
              ) : (
                <span className="text-xs text-muted-foreground">Not asked</span>
              )}
            </div>
            {f.asked && f.answer_summary && (
              <p className="mt-1 text-sm text-muted-foreground">{f.answer_summary}</p>
            )}
            {f.asked && f.better_answer_hint && (
              <p className="mt-1 text-sm italic">&ldquo;{f.better_answer_hint}&rdquo;</p>
            )}
          </li>
        ))}
      </ol>
    </div>
  );
}

function Section({ title, section }: { title: string; section: SectionFeedback }) {
  return (
    <section className="rounded-lg border bg-card p-4">
      <div className="flex items-baseline justify-between gap-3">
        <Heading>{title}</Heading>
        <Score value={section.score} />
      </div>
      <p className="mt-2 text-sm">{section.feedback}</p>
    </section>
  );
}

function Metrics({ m }: { m: DeliveryMetrics }) {
  const items: [string, string][] = [
    ["Speaking time", formatDuration(m.candidate_speaking_ms)],
    [
      "Avg. pause before answering",
      m.avg_response_latency_ms === null
        ? "n/a"
        : `${(m.avg_response_latency_ms / 1000).toFixed(1)}s`,
    ],
    ["Long pauses (>5s)", String(m.long_pauses)],
    ["Answers split by pauses", String(m.fragmented_turns)],
    ["“I don’t know”", String(m.dont_know_count)],
  ];
  return (
    <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1 text-sm md:grid-cols-3">
      {items.map(([label, value]) => (
        <div key={label} className="flex justify-between gap-2 border-b py-1">
          <dt className="text-muted-foreground">{label}</dt>
          <dd className="font-medium">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function BulletList({ title, items }: { title?: string; items: string[] }) {
  if (items.length === 0) return null;
  return (
    <div className="mt-3">
      {title && <Heading>{title}</Heading>}
      <ul className="mt-1 list-disc space-y-1 pl-5 text-sm">
        {items.map((item, i) => (
          <li key={i}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

function Heading({ children }: { children: React.ReactNode }) {
  return (
    <h4 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
      {children}
    </h4>
  );
}

function Score({ value }: { value: number | null }) {
  if (value === null) return <span className="text-sm text-muted-foreground">n/a</span>;
  return <span className="text-lg font-semibold">{value}/5</span>;
}

function Pill({ label, value }: { label: string; value: number | null }) {
  return (
    <span className="rounded-full border px-2 py-0.5">
      {label}:{" "}
      <span className="font-medium">{value === null ? "n/a" : `${value}/5`}</span>
    </span>
  );
}

function formatDuration(ms: number): string {
  const totalSeconds = Math.round(ms / 1000);
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return minutes > 0 ? `${minutes}m ${seconds}s` : `${seconds}s`;
}

function NotReached({ count }: { count: number }) {
  if (count === 0) return null;
  return (
    <p className="text-sm text-muted-foreground">
      {count === 1
        ? "1 more question was prepared, but there was no time for it."
        : `${count} more questions were prepared, but there was no time for them.`}
    </p>
  );
}
