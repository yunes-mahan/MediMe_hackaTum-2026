"use client";

import { use } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Clock } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { AppointmentSlip, HintLine } from "@/components/cases/patient-file";
import { FileExplorer } from "@/components/cases/file-explorer";
import { PatientAvatar } from "@/components/cases/patient-avatar";
import { Difficulty, LanguagePills, SpecialtyTag } from "@/components/cases/case-meta";
import { StartCall } from "@/components/cases/start-call";
import { ScenarioPractice } from "@/components/cases/scenario-practice";

const SEX = { female: "female", male: "male", diverse: "diverse" } as const;

/** The chart the student reads before the call, like a real doctor. */
export default function CasePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const chart = useQuery({ queryKey: ["case", id], queryFn: () => api.caseChart(id) });

  if (chart.error) {
    return (
      <Frame>
        <p className="text-sm text-destructive">
          {chart.error instanceof ApiError && chart.error.status === 404 ? "This patient does not exist." : "Could not load the patient."}
        </p>
      </Frame>
    );
  }
  const c = chart.data;
  if (!c) return <Frame><p className="text-sm text-muted-foreground">Loading…</p></Frame>;

  return (
    <Frame>
      <header className="flex flex-col gap-5 rounded-3xl border bg-card p-5 sm:flex-row sm:items-center sm:p-6">
        <PatientAvatar caseId={c.id} name={c.patient_name} size="xl" />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <SpecialtyTag c={c} />
            <span className="text-xs text-muted-foreground">{c.tasks.map((t) => t.name_en).join(" · ")}</span>
          </div>
          <h1 lang={c.language} className="mt-1 text-2xl font-bold sm:text-3xl">{c.title}</h1>
          <p className="mt-1 text-sm">
            <span className="font-medium">{c.patient_name}</span>
            <span className="text-muted-foreground">
              , {c.patient_age}, {SEX[c.patient_sex]}
              {c.occupation && ` · ${c.occupation}`}
            </span>
          </p>
          <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2">
            <LanguagePills languages={c.languages} />
            <Difficulty level={c.difficulty} />
            <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
              <Clock aria-hidden className="size-3.5" />
              {c.time_limit_minutes} minutes
            </span>
          </div>
        </div>
      </header>

      <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_340px]">
        <div className="min-w-0 space-y-8">
          <AppointmentSlip c={c} />
          <HintLine c={c} />

          <div className="lg:hidden">
            <StartCall c={c} />
          </div>

          {(c.chart.length > 0 || c.records.length > 0) && (
            <section>
              <h2 className="text-lg font-semibold">Patient file</h2>
              <p className="mt-1 text-sm text-muted-foreground">
                Everything on file, sorted into folders like a hospital record. You can open it during the call too.
              </p>
              <FileExplorer c={c} className="mt-3 h-[34rem]" />
            </section>
          )}

          <ScenarioPractice caseId={c.id} patientName={c.patient_name} language={c.language} />
        </div>

        <aside className="hidden lg:block">
          <div className="sticky top-20">
            <StartCall c={c} />
            <p className="mt-3 text-center text-xs text-muted-foreground">All patients are fictional.</p>
          </div>
        </aside>
      </div>
    </Frame>
  );
}

function Frame({ children }: { children: React.ReactNode }) {
  return (
    <div className="mx-auto max-w-6xl px-6 py-8">
      <Link href="/cases" className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft aria-hidden className="size-4" />
        All patients
      </Link>
      <div className="mt-4">{children}</div>
    </div>
  );
}
