"use client";

import { useRouter } from "next/navigation";
import Link from "next/link";
import { use, useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import {
  api,
  ApiError,
  LANGUAGES,
  DEFAULT_INTERVIEW_MINUTES,
  INTERVIEW_MINUTES,
  type InterviewMinutes,
  type Language,
  type LanguageSource,
} from "@/lib/api";
import { Button } from "@/components/ui/button";
import { NoQuestions } from "@/components/catalog/missing";
import {
  AboutThisJob,
  shareableSkills,
  useJobDetails,
} from "@/components/interview/about-this-job";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

type Params = { company: string; role: string };
const NONE_VALUE = "__none__";

const LANGUAGE_ITEMS = Object.entries(LANGUAGES).map(([value, label]) => ({
  value,
  label,
}));

const SOURCE_HINT: Record<LanguageSource, string> = {
  user: "",
  interviewer: "usual for this interviewer",
  project: "usual for this project",
  role: "usual for this role",
  company: "usual for this company",
  default: "default",
};

const MINUTE_ITEMS = INTERVIEW_MINUTES.map((m) => ({ value: String(m), label: `${m} minutes` }));

function isInterviewMinutes(value: number): value is InterviewMinutes {
  return (INTERVIEW_MINUTES as readonly number[]).includes(value);
}

function isLanguage(value: string | null): value is Language {
  return value !== null && value in LANGUAGES;
}

export default function InterviewSetupPage({
  params,
}: {
  params: Promise<Params>;
}) {
  const router = useRouter();
  const { company, role } = use(params);
  const companyName = decodeURIComponent(company);
  const roleId = decodeURIComponent(role);

  const [projectId, setProjectId] = useState<string>(NONE_VALUE);
  const [minutes, setMinutes] = useState<InterviewMinutes>(DEFAULT_INTERVIEW_MINUTES);
  const [interviewerId, setInterviewerId] = useState<string>(NONE_VALUE);
  // "About this job": typed, pasted, or filled from an uploaded project document.
  const [shareSkills, setShareSkills] = useState(false);
  const [saveProject, setSaveProject] = useState(false);
  const [projectName, setProjectName] = useState("");
  const [projectFocus, setProjectFocus] = useState("");
  const [projectTech, setProjectTech] = useState<string[]>([]);
  // null = follow the suggested default; set once the user picks a language.
  const [languageOverride, setLanguageOverride] = useState<Language | null>(
    null,
  );

  const selectedProjectId = projectId === NONE_VALUE ? null : projectId;
  const selectedInterviewerId =
    interviewerId === NONE_VALUE ? null : interviewerId;

  const rolesQ = useQuery({
    queryKey: ["roles", companyName],
    queryFn: () => api.listRoles(companyName),
  });
  const roleInfo = rolesQ.data?.find((r) => r.id === roleId);
  const roleTitle = roleInfo?.title ?? roleId;

  const projectsQ = useQuery({
    queryKey: ["projects", roleId],
    queryFn: () => api.listProjects(roleId),
  });
  const interviewersQ = useQuery({
    queryKey: ["interviewers", roleId],
    queryFn: () => api.listInterviewers(roleId),
  });

  const selectedProject = projectsQ.data?.find((p) => p.id === selectedProjectId) ?? null;
  const job = useJobDetails(selectedProject, roleInfo?.skills ?? []);
  const projectNotes = job.notes;
  const skills = job.skills;
  const shareable = shareableSkills(skills, selectedProject, roleInfo?.skills ?? []);

  const languageQ = useQuery({
    queryKey: ["language", roleId, selectedProjectId, selectedInterviewerId],
    queryFn: () =>
      api.defaultLanguage(roleId, {
        projectId: selectedProjectId,
        interviewerId: selectedInterviewerId,
      }),
  });
  const language: Language =
    languageOverride ?? languageQ.data?.language ?? "en";
  const languageHint =
    languageOverride === null && languageQ.data
      ? SOURCE_HINT[languageQ.data.source]
      : "";

  const startMutation = useMutation({
    mutationFn: () =>
      api.startSession({
        role_id: roleId,
        project_id: selectedProjectId,
        interviewer_id: selectedInterviewerId,
        duration_minutes: minutes,
        project_context: projectNotes.trim() || null,
        skills,
        // Shared on the role: only what the user added (see shareableSkills).
        skills_to_share: shareSkills ? shareable : [],
        save_skills_to_role: shareSkills && shareable.length > 0,
        save_as_project:
          !selectedProjectId && saveProject && projectName.trim()
            ? { name: projectName.trim(), focus: projectFocus.trim() || null, tech_stack: projectTech }
            : null,
        // Only send a language the user chose; otherwise the backend resolves it.
        language: languageOverride,
      }),
    onSuccess: (session) => {
      const params = new URLSearchParams({
        company: companyName,
        role: roleId,
      });
      router.push(`/interview/session/${session.session_id}?${params}`);
    },
  });

  return (
    <div className="mx-auto max-w-3xl px-6 py-10">
      <nav className="mb-4 text-sm text-muted-foreground">
        <Link href="/interview" className="hover:text-foreground">
          Companies
        </Link>{" "}
        &rsaquo;{" "}
        <Link
          href={`/interview/${encodeURIComponent(companyName)}`}
          className="hover:text-foreground"
        >
          {companyName}
        </Link>{" "}
        &rsaquo; <span className="text-foreground">{roleId}</span>
      </nav>

      <h1 className="text-2xl font-bold tracking-tight">
        Set up your interview
      </h1>
      <p className="mt-2 text-muted-foreground">
        Picking an interviewer gives them a specific style and voice. Picking a
        project focuses the questions on that work.
      </p>

      <div className="mt-6 space-y-4">
        <div>
          <label className="text-sm font-medium">Project (optional)</label>
          <Select
            value={projectId}
            items={[
              { value: NONE_VALUE, label: "Not selected" },
              ...(projectsQ.data ?? []).map((p) => ({ value: p.id, label: p.name })),
            ]}
            onValueChange={(v) => {
              const next = projectsQ.data?.find((p) => p.id === v) ?? null;
              job.onProjectChange(selectedProject, next);
              setProjectId(v ?? NONE_VALUE);
            }}
          >
            <SelectTrigger className="mt-1 w-full">
              <SelectValue placeholder="Not selected" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={NONE_VALUE}>Not selected</SelectItem>
              {projectsQ.data?.map((p) => (
                <SelectItem key={p.id} value={p.id}>
                  {p.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <AboutThisJob
          roleTitle={roleTitle}
          selectedProject={selectedProject}
          roleSkills={roleInfo?.skills ?? []}
          notes={projectNotes}
          onNotes={job.setNotes}
          skills={skills}
          onSkills={job.setSkills}
          shareSkills={shareSkills}
          onShareSkills={setShareSkills}
          saveProject={saveProject}
          onSaveProject={setSaveProject}
          projectName={projectName}
          onProjectName={setProjectName}
          onDraft={(draft) => {
            job.applyDraft(draft);
            if (!selectedProjectId) {
              setProjectName(draft.name);
              setProjectFocus(draft.focus);
              setProjectTech(draft.tech_stack);
            }
          }}
        />

        <div>
          <label className="text-sm font-medium">Interviewer (optional)</label>
          <Select
            value={interviewerId}
            items={[
              { value: NONE_VALUE, label: "Not selected" },
              ...(interviewersQ.data ?? []).map((iv) => ({
                value: iv.id,
                label: iv.persona_name ? `${iv.name} (${iv.persona_name})` : iv.name,
              })),
            ]}
            onValueChange={(v) => setInterviewerId(v ?? NONE_VALUE)}
          >
            <SelectTrigger className="mt-1 w-full">
              <SelectValue placeholder="Not selected" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={NONE_VALUE}>Not selected</SelectItem>
              {interviewersQ.data?.map((iv) => (
                <SelectItem key={iv.id} value={iv.id}>
                  {iv.name}
                  {iv.persona_name && ` (${iv.persona_name})`}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div>
          <label className="text-sm font-medium">Length</label>
          <Select
            value={String(minutes)}
            items={MINUTE_ITEMS}
            onValueChange={(v) => {
              const m = Number(v);
              if (isInterviewMinutes(m)) setMinutes(m);
            }}
          >
            <SelectTrigger className="mt-1 w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {MINUTE_ITEMS.map((m) => (
                <SelectItem key={m.value} value={m.value}>
                  {m.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <p className="mt-1 text-xs text-muted-foreground">
            No new questions in the last minute; the interview may run slightly over.
          </p>
        </div>

        <div>
          <label className="text-sm font-medium">Interview language</label>
          <Select
            value={language}
            items={LANGUAGE_ITEMS}
            onValueChange={(v) => {
              if (isLanguage(v)) setLanguageOverride(v);
            }}
          >
            <SelectTrigger className="mt-1 w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {LANGUAGE_ITEMS.map((l) => (
                <SelectItem key={l.value} value={l.value}>
                  {l.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          {languageHint && (
            <p className="mt-1 text-xs text-muted-foreground">
              Suggested: {LANGUAGES[language]}, {languageHint}
            </p>
          )}
        </div>
      </div>

      {startMutation.error instanceof ApiError && startMutation.error.status === 404 ? (
        <div className="mt-6">
          <NoQuestions company={companyName} roleId={roleId} roleTitle={roleTitle} />
        </div>
      ) : (
        startMutation.error && (
          <p className="mt-4 text-sm text-destructive">
            Error: {(startMutation.error as Error).message}
          </p>
        )
      )}

      <div className="mt-6">
        <Button
          onClick={() => startMutation.mutate()}
          disabled={startMutation.isPending || (!selectedProjectId && saveProject && !projectName.trim())}
        >
          {startMutation.isPending
            ? projectNotes.trim() || skills.length || selectedProjectId
              ? "Picking the most relevant questions…"
              : "Preparing…"
            : "Continue"}
        </Button>
      </div>
    </div>
  );
}