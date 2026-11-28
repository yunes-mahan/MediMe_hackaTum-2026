"use client";

import { useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { FileUp } from "lucide-react";
import { api, ApiError, type Project, type ProjectDraft } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { SkillsInput } from "@/components/catalog/skills-input";
import { skillKey } from "@/lib/skills";

export function mergeSkills(current: string[], extra: string[]): string[] {
  const out = [...current];
  for (const s of extra) {
    if (s && !out.some((x) => skillKey(x) === skillKey(s))) out.push(s);
  }
  return out.slice(0, 20);
}

/**
 * Skills worth sharing on the role: what the user added, not the selected
 * project's own technologies (those stay on the project) and not what the
 * role already has.
 */
export function shareableSkills(
  skills: string[],
  project: Project | null,
  roleSkills: string[],
): string[] {
  const known = new Set([...(project?.tech_stack ?? []), ...roleSkills].map(skillKey));
  return skills.filter((s) => !known.has(skillKey(s)));
}

/**
 * Skills and notes for "About this job", pre-filled from the selected project
 * (description, tech stack) and the role's shared skills. Until the user edits
 * them they follow the selection; after that, switching projects swaps only the
 * project's own technologies and keeps what the user added.
 */
export function useJobDetails(project: Project | null, roleSkills: string[]) {
  const [skillsEdit, setSkillsEdit] = useState<string[] | null>(null);
  const [notesEdit, setNotesEdit] = useState<string | null>(null);
  const defaults = {
    skills: mergeSkills(roleSkills, project?.tech_stack ?? []),
    notes: project?.focus ?? "",
  };
  const skills = skillsEdit ?? defaults.skills;
  const notes = notesEdit ?? defaults.notes;

  /** Call from the project dropdown's change handler. */
  const onProjectChange = (previous: Project | null, next: Project | null) => {
    if (skillsEdit) {
      const old = new Set((previous?.tech_stack ?? []).map(skillKey));
      setSkillsEdit(
        mergeSkills(
          skillsEdit.filter((s) => !old.has(skillKey(s))),
          next?.tech_stack ?? [],
        ),
      );
    }
    // Notes that are still just the old project's description follow the new one.
    if (notesEdit !== null && notesEdit.trim() === (previous?.focus ?? "").trim()) setNotesEdit(null);
  };

  /** Merge what an uploaded project document found. */
  const applyDraft = (draft: ProjectDraft) => {
    setSkillsEdit(mergeSkills(skills, [...draft.skills, ...draft.tech_stack]));
    const fromDoc = [draft.focus, draft.notes].filter(Boolean).join(" ");
    if (!notes.trim() || notes === defaults.notes) setNotesEdit(fromDoc);
  };

  return {
    skills,
    notes,
    setSkills: setSkillsEdit,
    setNotes: setNotesEdit,
    onProjectChange,
    applyDraft,
    /** True when the fields still show exactly what the selection pre-filled. */
    untouched: skillsEdit === null && notesEdit === null,
  };
}

/**
 * Everything the candidate knows about the job: skills, notes or a pasted
 * posting, or a project document that fills these in. Used to pick the most
 * relevant questions and for the interviewer's follow-ups.
 */
export function AboutThisJob({
  roleTitle,
  selectedProject,
  roleSkills = [],
  allowSharing = true,
  notes,
  onNotes,
  skills,
  onSkills,
  shareSkills,
  onShareSkills,
  saveProject,
  onSaveProject,
  projectName,
  onProjectName,
  onDraft,
}: {
  roleTitle: string;
  selectedProject: Project | null;
  /** Skills already shared on the role (not offered again). */
  roleSkills?: string[];
  /** Interview setup can share skills / save a project; Practice only reads. */
  allowSharing?: boolean;
  notes: string;
  onNotes: (v: string) => void;
  skills: string[];
  onSkills: (v: string[]) => void;
  shareSkills: boolean;
  onShareSkills: (v: boolean) => void;
  saveProject: boolean;
  onSaveProject: (v: boolean) => void;
  projectName: string;
  onProjectName: (v: string) => void;
  onDraft: (draft: ProjectDraft) => void;
}) {
  const fileRef = useRef<HTMLInputElement | null>(null);
  const extract = useMutation({ mutationFn: (file: File) => api.extractProject(file) });
  const uploadError =
    extract.error instanceof ApiError
      ? ((extract.error.body as { detail?: string })?.detail ?? extract.error.message)
      : extract.error?.message;
  const hasInfo = notes.trim() !== "" || skills.length > 0;
  const shareable = shareableSkills(skills, selectedProject, roleSkills);

  return (
    <section className="space-y-4 rounded-lg border p-4">
      <div>
        <h2 className="text-sm font-medium">About this job (optional)</h2>
        <p className="mt-1 text-xs text-muted-foreground">
          The more we know, the more relevant the questions. The interviewer also uses this for
          follow-ups. It stays private unless you choose to share it below.
        </p>
      </div>

      {selectedProject && (
        <p className="rounded border bg-muted/40 p-2 text-xs text-muted-foreground">
          Filled in from the project <span className="font-medium text-foreground">{selectedProject.name}</span>.
          Remove what does not apply and add what is missing.
        </p>
      )}

      <div className="flex flex-wrap items-center gap-3">
        <input
          ref={fileRef}
          type="file"
          accept=".pptx,.pdf,.docx,.txt"
          className="sr-only"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) extract.mutate(file, { onSuccess: onDraft });
            e.target.value = ""; // allow re-uploading the same file
          }}
        />
        <Button type="button" variant="outline" disabled={extract.isPending} onClick={() => fileRef.current?.click()}>
          <FileUp className="size-4" />
          {extract.isPending ? "Reading document…" : "Upload project document"}
        </Button>
        <span className="text-xs text-muted-foreground">
          PowerPoint, PDF or Word. Fills in the fields below; nothing is saved and the file is not kept.
        </span>
      </div>
      {extract.data && !extract.isPending && (
        <p className="text-xs text-emerald-700 dark:text-emerald-400">
          Filled in from the document. Check and edit as needed.
          {extract.data.truncated && " The document was long, so only the first part was read."}
        </p>
      )}
      {uploadError && <p className="text-sm text-destructive">{uploadError}</p>}

      <div className="space-y-1">
        <label htmlFor="job-skills" className="text-sm font-medium">
          Skills and technologies
        </label>
        <SkillsInput id="job-skills" value={skills} onChange={onSkills} />
        {allowSharing && shareable.length > 0 && (
          <label className="flex items-start gap-2 pt-1 text-sm">
            <input
              type="checkbox"
              checked={shareSkills}
              onChange={(e) => onShareSkills(e.target.checked)}
              className="mt-0.5"
            />
            <span>
              Add {shareable.length === 1 ? "1 new skill" : `${shareable.length} new skills`} (
              {shareable.join(", ")}) to the {roleTitle} role, so colleagues get relevant questions
              too
            </span>
          </label>
        )}
      </div>

      <div className="space-y-1">
        <label htmlFor="job-notes" className="text-sm font-medium">
          Anything else you know
        </label>
        <textarea
          id="job-notes"
          value={notes}
          onChange={(e) => onNotes(e.target.value)}
          maxLength={3000}
          rows={4}
          placeholder="Paste the job posting, or describe the team, product or project."
          className="w-full resize-y rounded border bg-background p-2 text-sm"
        />
      </div>

      {allowSharing && !selectedProject && (hasInfo || projectName) && (
        <div className="space-y-2">
          <label className="flex items-start gap-2 text-sm">
            <input
              type="checkbox"
              checked={saveProject}
              onChange={(e) => onSaveProject(e.target.checked)}
              className="mt-0.5"
            />
            <span>
              Save this as a project so colleagues can pick it
              <span className="block text-xs text-muted-foreground">
                Saves the project name, a one-line description and the technologies. Your notes
                stay private. Skip this if the project is confidential.
              </span>
            </span>
          </label>
          {saveProject && (
            <input
              aria-label="Project name"
              placeholder="Project name, e.g. Service Manual Assistant"
              value={projectName}
              onChange={(e) => onProjectName(e.target.value)}
              maxLength={100}
              className="w-full rounded border bg-background px-3 py-2 text-sm"
            />
          )}
        </div>
      )}
    </section>
  );
}
