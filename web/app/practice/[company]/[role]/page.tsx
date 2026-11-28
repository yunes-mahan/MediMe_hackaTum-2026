"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { use, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { QuestionCard } from "@/components/practice/question-card";
import { VoiceQuestionCard } from "@/components/practice/voice-question-card";
import { NoQuestions } from "@/components/catalog/missing";
import { GoodToKnow } from "@/components/catalog/good-to-know";
import { VideoShelf } from "@/components/videos/video-shelf";
import { Button, buttonVariants } from "@/components/ui/button";

type Params = { company: string; role: string };

type Mode = "text" | "voice";

/**
 * Practice: read and answer questions of a role. The 10 most relevant first
 * (topped up from similar roles if the role has fewer); "Show all" lists every
 * question asked here. Project, interviewer and job details belong to the live
 * interview, which chooses its questions from them.
 */
export default function PracticeQuestionsPage({
  params,
}: {
  params: Promise<Params>;
}) {
  const { company, role } = use(params);
  const companyName = decodeURIComponent(company);
  const roleId = decodeURIComponent(role);

  // Mode is chosen once before the questions and lives in the URL, so refresh
  // and shared links keep it. Changing it means going back a step.
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const modeParam = searchParams.get("mode");
  const mode: Mode | null = modeParam === "voice" || modeParam === "text" ? modeParam : null;
  const chooseMode = (next: Mode) => router.push(`${pathname}?mode=${next}`);

  const rolesQ = useQuery({ queryKey: ["roles", companyName], queryFn: () => api.listRoles(companyName) });
  const roleInfo = rolesQ.data?.find((r) => r.id === roleId);
  const goodToKnowQ = useQuery({ queryKey: ["good-to-know", roleId], queryFn: () => api.goodToKnow(roleId) });

  // Read-only: browsing Practice must not create interview sessions.
  const [showAll, setShowAll] = useState(false);
  const questionsQ = useQuery({
    queryKey: ["role-questions", roleId, showAll],
    queryFn: () => api.listRoleQuestions(roleId, showAll ? { all: true } : { limit: 10 }),
    placeholderData: (previous) => previous,
  });

  const questions = questionsQ.data?.questions ?? [];
  const totalOwn = questionsQ.data?.total_own ?? null;
  const roleTitle = questionsQ.data?.role_title ?? roleInfo?.title ?? roleId;

  return (
    <div className="mx-auto max-w-6xl px-6 py-10">
      <nav className="mb-4 text-sm text-muted-foreground">
        <Link href="/practice" className="hover:text-foreground">
          Companies
        </Link>{" "}
        &rsaquo;{" "}
        <Link href={`/practice/${encodeURIComponent(companyName)}`} className="hover:text-foreground">
          {companyName}
        </Link>{" "}
        &rsaquo;{" "}
        {mode ? (
          <>
            <Link href={pathname} className="hover:text-foreground">
              {roleTitle}
            </Link>{" "}
            &rsaquo; <span className="text-foreground">{MODES[mode].label}</span>
          </>
        ) : (
          <span className="text-foreground">{roleTitle}</span>
        )}
      </nav>

      <h1 className="text-2xl font-bold tracking-tight">
        {companyName} &middot; {roleTitle}
      </h1>

      <div className="mt-4 space-y-4">
        <GoodToKnow roleId={roleId} items={goodToKnowQ.data ?? []} />
        <VideoShelf company={companyName} />
      </div>

      {!mode && <ModeChooser onChoose={chooseMode} />}

      {mode && (
        <>
          <p className="mt-2 text-muted-foreground">{MODES[mode].instructions}</p>

          <div className="mt-6 flex flex-wrap items-center gap-3">
            <span className="text-sm text-muted-foreground">
              {showAll
                ? `All ${questions.length} questions asked for this role`
                : `The ${questions.length} most relevant questions${totalOwn ? ` (${totalOwn} asked for this role)` : ""}`}
            </span>
            <Button
              size="sm"
              variant="secondary"
              className="bg-amber-100 text-amber-900 hover:bg-amber-200 dark:bg-amber-900/40 dark:text-amber-100 dark:hover:bg-amber-900/60"
              disabled={questionsQ.isFetching}
              onClick={() => setShowAll((s) => !s)}
            >
              {questionsQ.isFetching ? "Loading…" : showAll ? "Back to the 10 most relevant" : "Show all questions"}
            </Button>
          </div>

          <div className="mt-6">
            {questionsQ.isLoading && <p className="text-sm text-muted-foreground">Loading questions…</p>}
            {questionsQ.error && (
              <p className="text-sm text-destructive">Error: {(questionsQ.error as Error).message}</p>
            )}

            {questionsQ.isSuccess && questions.length === 0 && (
              <NoQuestions company={companyName} roleId={roleId} roleTitle={roleTitle} />
            )}

            {questions.length > 0 && (
              <>
                <div className="space-y-4">
                  {questions.map((q, idx) => {
                    const cardProps = {
                      question: q,
                      index: idx,
                      roleId,
                      projectId: null,
                      roleTitle,
                      companyName,
                      interviewerPersonaPrompt: null,
                    };
                    const Card = mode === "voice" ? VoiceQuestionCard : QuestionCard;
                    // key includes mode so switching resets each card cleanly.
                    return (
                      <div key={`${mode}-${q.id}`} className="space-y-2">
                        <Card {...cardProps} />
                        {q.follow_ups.length > 0 && (
                          // Follow-ups belong to the main question and use its image.
                          <div className="ml-3 space-y-2 border-l-2 pl-3 sm:ml-6 sm:pl-4">
                            {q.follow_ups.map((text, i) => (
                              <Card
                                key={i}
                                {...cardProps}
                                question={{ ...q, text, image_id: null, follow_ups: [] }}
                                followUp={{ mainText: q.text, number: i + 1 }}
                              />
                            ))}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
                <LivePracticeCard companyName={companyName} roleId={roleId} />
              </>
            )}
          </div>
        </>
      )}
    </div>
  );
}

const MODES: Record<Mode, { label: string; summary: string; instructions: string }> = {
  text: {
    label: "Text",
    summary:
      "Type your answers. You can also dictate them. Good for working on content and structure.",
    instructions:
      "Write or dictate an answer, edit it, then get feedback on each question.",
  },
  voice: {
    label: "Voice",
    summary:
      "Answer out loud like in a real interview. Hear yourself back and see your pace and pauses.",
    instructions:
      "Press Answer, speak, then press Done. Feedback comes automatically and you can listen to yourself.",
  },
};

function ModeChooser({ onChoose }: { onChoose: (mode: Mode) => void }) {
  return (
    <section className="mt-6">
      <h2 className="text-lg font-semibold">How do you want to practice?</h2>
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        {(Object.keys(MODES) as Mode[]).map((m) => (
          <button
            key={m}
            onClick={() => onChoose(m)}
            className="rounded-lg border bg-card p-5 text-left transition-colors hover:border-foreground focus-visible:outline-2 focus-visible:outline-offset-2"
          >
            <span className="text-base font-semibold">{MODES[m].label}</span>
            <p className="mt-2 text-sm text-muted-foreground">
              {MODES[m].summary}
            </p>
          </button>
        ))}
      </div>
    </section>
  );
}

/** End of the list: the live interview for this role, where project, interviewer and job details are chosen. */
function LivePracticeCard({ companyName, roleId }: { companyName: string; roleId: string }) {
  return (
    <div className="mt-8 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-primary/30 bg-primary/5 p-5">
      <div>
        <h2 className="font-semibold">Ready to practice it live?</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          A voice interview with an AI interviewer. You can choose the project, the interviewer and describe the
          job first.
        </p>
      </div>
      <Link
        href={`/interview/${encodeURIComponent(companyName)}/${encodeURIComponent(roleId)}`}
        className={buttonVariants({ size: "lg" })}
      >
        Set up a live interview
      </Link>
    </div>
  );
}
