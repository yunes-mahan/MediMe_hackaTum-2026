"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation } from "@tanstack/react-query";
import { Mic, Phone, TriangleAlert } from "lucide-react";
import { api, type CaseChart, type ConsultationLanguage } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { errorText } from "@/components/auth/auth-form";
import { PatientAvatar } from "@/components/cases/patient-avatar";
import { cn } from "@/lib/utils";

const LANGUAGES: { value: ConsultationLanguage; label: string }[] = [
  { value: "en", label: "English" },
  { value: "de", label: "German" },
];

/** Choose the consultation language and start a voice call with the patient. */
export function StartCall({ c }: { c: CaseChart }) {
  const router = useRouter();
  const [language, setLanguage] = useState<ConsultationLanguage>(c.language);
  const start = useMutation({
    mutationFn: () => api.startPatientSession(c.id, language),
    onSuccess: ({ session_id }) => router.push(`/cases/session/${session_id}`),
  });
  const proficiency = c.languages.find((l) => l.code === language)?.proficiency;
  const languageLabel = language === "de" ? "German" : "English";
  const warning = !proficiency
    ? "The patient does not speak this language."
    : proficiency === "basic" || proficiency === "poor"
      ? `The patient speaks only ${proficiency === "basic" ? "basic" : "very little"} ${languageLabel}.`
      : null;

  return (
    <section className="rounded-3xl border bg-card p-5 shadow-sm">
      <div className="flex items-center gap-3">
        <span className="relative">
          <PatientAvatar caseId={c.id} name={c.patient_name} size="md" />
          <span aria-hidden className="absolute bottom-0 right-0 size-3.5 rounded-full border-2 border-card bg-success" />
        </span>
        <div>
          <h2 className="font-semibold">Talk to {c.patient_name.split(" ")[0]}</h2>
          <p className="text-xs text-muted-foreground">Voice call · up to {c.time_limit_minutes} minutes</p>
        </div>
      </div>

      <fieldset className="mt-5">
        <legend className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Language</legend>
        <div className="mt-2 grid grid-cols-2 gap-1 rounded-xl bg-muted p-1">
          {LANGUAGES.map((l) => (
            <button
              key={l.value}
              type="button"
              aria-pressed={language === l.value}
              onClick={() => setLanguage(l.value)}
              className={cn(
                "rounded-lg px-3 py-1.5 text-sm transition-colors",
                language === l.value ? "bg-card font-medium shadow-sm" : "text-muted-foreground hover:text-foreground",
              )}
            >
              {l.label}
            </button>
          ))}
        </div>
      </fieldset>
      {warning && (
        <p className="mt-3 flex gap-2 rounded-lg bg-warning-soft p-2.5 text-xs text-warning">
          <TriangleAlert aria-hidden className="size-4 shrink-0" />
          {warning}
        </p>
      )}

      <Button size="lg" className="mt-5 w-full" onClick={() => start.mutate()} disabled={start.isPending}>
        <Phone aria-hidden className="size-4" />
        {start.isPending ? "Starting…" : "Start the conversation"}
      </Button>
      <p className="mt-3 flex items-center gap-1.5 text-xs text-muted-foreground">
        <Mic aria-hidden className="size-3.5" />
        You need a microphone. You end the call when you are done.
      </p>
      {start.error && <p className="mt-2 text-sm text-destructive">{errorText(start.error)}</p>}
    </section>
  );
}
