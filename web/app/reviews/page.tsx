"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { PatientAvatar } from "@/components/cases/patient-avatar";

const STATUS = { open: "To review", answered: "Reviewed", declined: "Declined", withdrawn: "Withdrawn" } as const;

/** Tutors: conversations students shared, open ones first. */
export default function ReviewsPage() {
  const reviews = useQuery({ queryKey: ["reviews"], queryFn: api.reviews });
  return (
    <div className="mx-auto max-w-4xl px-6 py-10">
      <h1 className="text-3xl font-bold">Reviews</h1>
      <p className="mt-2 text-muted-foreground">Conversations students shared with you, for feedback or as an exam.</p>
      {reviews.error && <p className="mt-4 text-sm text-destructive">{(reviews.error as Error).message}</p>}
      {reviews.data?.length === 0 && <p className="mt-6 text-sm text-muted-foreground">Nothing shared with you yet.</p>}
      <ul className="mt-6 divide-y overflow-hidden rounded-2xl border bg-card text-sm">
        {reviews.data?.map((r) => (
          <li key={r.session_id}>
            <Link href={`/reviews/${r.session_id}`} className="flex flex-wrap items-center gap-x-4 gap-y-1 p-3 hover:bg-muted/50">
              <PatientAvatar caseId={r.case_id} name={r.patient_name} size="sm" />
              <span className="min-w-40 flex-1 font-medium">{r.case_title}</span>
              <span>{r.student_name ?? "Removed account"}</span>
              <span className="text-muted-foreground">{r.request.purpose === "exam" ? "Exam" : "Feedback"}</span>
              <span className={r.request.status === "open" ? "font-medium text-warning" : "text-muted-foreground"}>
                {STATUS[r.request.status]}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
