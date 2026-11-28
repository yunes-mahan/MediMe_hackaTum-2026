"use client";

import { useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  api,
  ApiError,
  CODE_LANGUAGES,
  QUESTION_TYPES,
  SENIORITIES,
  type CodeLanguage,
  type ContributionBundle,
  type ContributionResult,
  type ExtractionDraft,
  type Interviewer,
  type Language,
  type NameCheck,
  type QuestionMatch,
  type QuestionDraft,
  type QuestionType,
  type Seniority,
  type TipIn,
  type TipKind,
  TIP_KINDS,
} from "@/lib/api";
import { ArrowDown, ArrowUp, Code, ImagePlus, Loader2, X } from "lucide-react";
import { QuestionImage } from "@/components/questions/question-image";
import { Button, buttonVariants } from "@/components/ui/button";
import { ResearchStatus, useResearchJob } from "@/components/research/research-status";
import { VoiceNotes } from "@/components/contribute/voice-notes";
import {
  Choice,
  Field,
  LANGUAGE_OPTIONS,
  LanguageField,
  OptionalSection,
  orNull,
  TextArea,
  TextInput,
} from "@/components/contribute/fields";

// ---------- State ----------

const NEW = "__new__";
const enc = encodeURIComponent;

// "New" company/role must be confirmed (checked against existing ones) before the
// next step opens, so later checks always compare against known items.
type CompanyState =
  | { mode: "existing"; name: string | null }
  | {
      mode: "new";
      name: string;
      industry: string;
      website: string;
      hq: string;
      language: Language | null;
      confirmed: boolean;
    };
type RoleState =
  | { mode: "existing"; id: string | null }
  | { mode: "new"; title: string; seniority: Seniority | null; description: string; confirmed: boolean };
/** Duplicate check result for one question, and the user's (or AI's) decision. */
type QuestionCheck = {
  matches: QuestionMatch[];
  decision: null | { mergeInto: string } | "different";
};
type ProjectState =
  | { mode: "none" }
  | { mode: "existing"; id: string }
  | { mode: "new"; name: string; focus: string; techStack: string };
type InterviewerState =
  | { mode: "none" }
  | { mode: "existing"; id: string }
  | { mode: "new"; name: string };
type QuestionState = {
  key: string;
  text: string;
  type: QuestionType | null;
  difficulty: string | null;
  real: boolean;
  /** People who asked it together (a panel); always at least one row. */
  interviewers: InterviewerState[];
  date: string;
  note: string;
  /** Uploaded image (e.g. "the plot below") and what the AI sees in it. */
  image: { id: string; description: string | null } | null;
  /** Code the candidate is shown; `restored` = indentation was rebuilt, ask to check. */
  code: { text: string; language: CodeLanguage; restored: boolean } | null;
  /** Asked right after it, in order; they share its image. */
  followUps: string[];
  /** The contributor's advice on how to answer it. */
  answerTip: string;
  /** From the notes; never shown or translated, saved with the question. */
  language: Language | null;
  check: QuestionCheck | null;
};
/** A Good to know entry being edited. */
type TipState = { key: string; text: string; kind: TipKind; language: Language | null };
/** One role of the submission with its questions and Good to know entries. */
type GroupState = {
  key: string;
  role: RoleState;
  project: ProjectState;
  questions: QuestionState[];
  tips: TipState[];
  findOnWeb: boolean;
  /** The notes named no role: roles the questions probably belong to (a hint only). */
  roleSuggestions: ExtractionDraft["role_suggestions"];
};

const newCompany = (name = ""): Extract<CompanyState, { mode: "new" }> => ({
  mode: "new", name, industry: "", website: "", hq: "", language: null, confirmed: false,
});
const newRole = (title = "", confirmed = false): Extract<RoleState, { mode: "new" }> => ({
  mode: "new", title, seniority: null, description: "", confirmed,
});
const emptyQuestion = (): QuestionState => ({
  key: crypto.randomUUID(),
  text: "",
  type: null,
  difficulty: null,
  real: false,
  interviewers: [{ mode: "none" }],
  date: "",
  note: "",
  image: null,
  code: null,
  followUps: [],
  answerTip: "",
  language: null,
  check: null,
});
const newTip = (): TipState => ({ key: crypto.randomUUID(), text: "", kind: "preparation", language: null });
const newGroup = (role: RoleState, questions: QuestionState[] = []): GroupState => ({
  key: crypto.randomUUID(),
  role,
  project: { mode: "none" },
  questions,
  tips: [],
  findOnWeb: false,
  roleSuggestions: [],
});

const normalize = (s: string) => s.split(/\s+/).filter(Boolean).join(" ").toLowerCase();

const MAX_INTERVIEWERS = 3;
const MAX_FOLLOW_UPS = 5;
const MAX_ROLE_GROUPS = 5;
/** Move target: the company's questions for all roles. */
const ALL_ROLES = "__all_roles__";
const MAX_TIPS = 20;

const filledQuestions = (g: GroupState) => g.questions.filter((q) => q.text.trim());
const filledTips = (tips: TipState[]) => tips.filter((t) => t.text.trim());
const existingRoleId = (g: GroupState) => (g.role.mode === "existing" ? g.role.id : null);
const tipsIn = (tips: TipState[]): TipIn[] =>
  filledTips(tips).map((t) => ({ text: t.text.trim(), kind: t.kind, language: t.language }));

/** Names found in a file: known people at the company are picked, others become new. */
function interviewersFromNames(
  names: string[],
  known: { id: string; name: string }[],
  real: boolean,
): InterviewerState[] {
  const rows = names.slice(0, MAX_INTERVIEWERS).flatMap((name): InterviewerState[] => {
    const match = known.find((k) => normalize(k.name) === normalize(name));
    if (match) return [{ mode: "existing", id: match.id }];
    return real ? [{ mode: "new", name }] : [];
  });
  return rows.length ? rows : [{ mode: "none" }];
}

/** Filled rows only, each person once. */
function interviewerChoices(rows: InterviewerState[]): NonNullable<QuestionDraft["interviewers"]> {
  const seen = new Set<string>();
  return rows.flatMap((row) => {
    const key =
      row.mode === "existing" ? `id:${row.id}` : row.mode === "new" ? `name:${normalize(row.name)}` : "";
    if (!key || key === "name:" || seen.has(key)) return [];
    seen.add(key);
    return [row.mode === "existing" ? { existing_id: row.id } : { new_name: (row as { name: string }).name.trim() }];
  });
}

// ---------- Component ----------

export type NextStep = "practice" | "interview";

/**
 * variant "contribute": share questions (questions required, file upload).
 * variant "setup": add a missing company/role from Practice or Interview;
 * questions are optional and the web search is on by default.
 */
export function ContributeForm({
  initialCompany,
  initialRole,
  initialNewCompanyName = "",
  variant = "contribute",
  next = null,
}: {
  initialCompany: string | null;
  /** Setup: prefill the new company's name (e.g. from a search with no results). */
  initialNewCompanyName?: string;
  initialRole: string | null;
  variant?: "contribute" | "setup";
  next?: NextStep | null;
}) {
  const setup = variant === "setup";
  const queryClient = useQueryClient();
  const [company, setCompany] = useState<CompanyState>(
    setup && !initialCompany ? newCompany(initialNewCompanyName) : { mode: "existing", name: initialCompany },
  );
  // One group per role; setup always has exactly one.
  const [groups, setGroups] = useState<GroupState[]>(() => [
    {
      ...newGroup(setup ? newRole() : { mode: "existing", id: initialRole }, setup ? [] : [emptyQuestion()]),
      findOnWeb: setup,
    },
  ]);
  const [companyTips, setCompanyTips] = useState<TipState[]>([]);
  // Asked in every role at the company (e.g. "How long have you been at Reply?"): stored once.
  const [companyQuestions, setCompanyQuestions] = useState<QuestionState[]>([]);
  // From the notes: the interview language and whether the text says it.
  const [interviewLanguage, setInterviewLanguage] = useState<{
    value: Language | null;
    source: ExtractionDraft["language_source"] | null;
  }>({ value: null, source: null });
  const [fromFile, setFromFile] = useState<{ name: string; truncated: boolean } | null>(null);
  // Names from the upload that may be interviewers; the user decides.
  const [unclearNames, setUnclearNames] = useState<string[]>([]);
  const [tried, setTried] = useState(false);

  const existingCompany = company.mode === "existing" ? company.name : null;
  const companies = useQuery({ queryKey: ["companies"], queryFn: api.listCompanies });
  const roles = useQuery({
    queryKey: ["roles", existingCompany],
    queryFn: () => api.listRoles(existingCompany!),
    enabled: Boolean(existingCompany),
  });
  const industries = useQuery({ queryKey: ["industries"], queryFn: api.listIndustries });

  const save = useMutation({
    mutationFn: api.contribute,
    // New companies, roles and questions must show up everywhere right away.
    onSuccess: () => queryClient.invalidateQueries(),
  });

  // 422 issues keyed by their path in the bundle, e.g. "roles.0.questions.0.text".
  const issues = save.error instanceof ApiError ? save.error.issues : [];
  const fieldError = (path: string) =>
    issues.find((i) => i.loc.slice(1).join(".") === path)?.msg.replace(/^Value error, /, "");
  const bundleError = issues.find((i) => i.loc.length <= 1)?.msg.replace(/^Value error, /, "");
  const requestError =
    save.error && !issues.length
      ? save.error instanceof ApiError
        ? ((save.error.body as { detail?: string })?.detail ?? save.error.message)
        : save.error.message
      : null;

  // ---------- Groups ----------

  const updateGroup = (key: string, patch: (g: GroupState) => Partial<GroupState>) =>
    setGroups((gs) => gs.map((g) => (g.key === key ? { ...g, ...patch(g) } : g)));
  /** Every group's role, e.g. after the company changed. */
  const resetRoles = (role: (g: GroupState) => RoleState) =>
    setGroups((gs) =>
      gs.map((g) => ({
        ...g,
        role: role(g),
        project: { mode: "none" },
        // Duplicates are checked per role: a different role means a new check.
        questions: g.questions.map((q) => ({ ...q, check: null })),
      })),
    );
  const addGroup = () =>
    setGroups((gs) => [
      ...gs,
      newGroup(company.mode === "new" ? newRole("", company.confirmed) : { mode: "existing", id: null }, [emptyQuestion()]),
    ]);
  /** Move a question to another role, or to/from "all roles" (ALL_ROLES). */
  const moveQuestion = (questionKey: string, toKey: string) => {
    const question = [...companyQuestions, ...groups.flatMap((g) => g.questions)].find((q) => q.key === questionKey);
    if (!question) return;
    // Duplicates are checked per role (or per company): a new place means a new check.
    const moved = { ...question, check: null };
    setCompanyQuestions((qs) => [...qs.filter((q) => q.key !== questionKey), ...(toKey === ALL_ROLES ? [moved] : [])]);
    setGroups((gs) =>
      gs.map((g) => {
        const rest = g.questions.filter((q) => q.key !== questionKey);
        return { ...g, questions: g.key === toKey ? [...rest, moved] : rest };
      }),
    );
  };

  const filledCompanyQuestions = companyQuestions.filter((q) => q.text.trim());
  const allQuestions = [...filledCompanyQuestions, ...groups.flatMap(filledQuestions)];
  // New details are worth saving on their own (similar roles lend questions);
  // only a submission that adds nothing is pointless.
  const hasContent =
    company.mode === "new" ||
    filledTips(companyTips).length > 0 ||
    filledCompanyQuestions.length > 0 ||
    groups.some(
      (g) =>
        g.role.mode === "new" ||
        g.project.mode === "new" ||
        filledQuestions(g).length > 0 ||
        filledTips(g.tips).length > 0 ||
        g.findOnWeb,
    );

  // ---------- Upload ----------

  /** "Yes, interviewer": add the person to every question asked in a real interview. */
  const confirmInterviewer = (name: string) => {
    setGroups((gs) =>
      gs.map((g) => {
        const roleId = existingRoleId(g);
        const known = (roleId ? queryClient.getQueryData<Interviewer[]>(["interviewers", roleId]) : null) ?? [];
        const match = known.find((iv) => normalize(iv.name) === normalize(name));
        const row: InterviewerState = match ? { mode: "existing", id: match.id } : { mode: "new", name };
        const same = (r: InterviewerState) =>
          (r.mode === "existing" && row.mode === "existing" && r.id === row.id) ||
          (r.mode === "new" && normalize(r.name) === normalize(name));
        return {
          ...g,
          questions: g.questions.map((q) => {
            if (!q.real || q.interviewers.some(same)) return q;
            const filled = q.interviewers.filter((r) => r.mode !== "none");
            return filled.length >= MAX_INTERVIEWERS ? q : { ...q, interviewers: [...filled, row] };
          }),
        };
      }),
    );
    setCompanyQuestions((qs) =>
      qs.map((q) => {
        const same = (r: InterviewerState) => r.mode === "new" && normalize(r.name) === normalize(name);
        if (!q.real || q.interviewers.some(same)) return q;
        const filled = q.interviewers.filter((r) => r.mode !== "none");
        return filled.length >= MAX_INTERVIEWERS ? q : { ...q, interviewers: [...filled, { mode: "new", name }] };
      }),
    );
    setUnclearNames((names) => names.filter((n) => n !== name));
  };
  const dismissName = (name: string) => setUnclearNames((names) => names.filter((n) => n !== name));

  const applyDraft = async (draft: ExtractionDraft, fileName: string) => {
    const companyIsNew = Boolean(draft.company_name && !draft.company_exists);
    if (draft.company_name && draft.company_exists) {
      setCompany({ mode: "existing", name: draft.company_name });
    } else {
      setCompany(
        draft.company_name
          ? {
              ...newCompany(draft.company_name),
              industry: draft.company_industry ?? "",
              hq: draft.company_hq ?? "",
              website: draft.company_website ?? "",
            }
          : { mode: "existing", name: null },
      );
    }

    // Match interviewer names to people already known at the company.
    const known = new Map<string, Interviewer[]>();
    for (const r of draft.roles) {
      if (r.existing_id && !known.has(r.existing_id)) {
        const roleId = r.existing_id;
        known.set(
          roleId,
          await queryClient.fetchQuery({ queryKey: ["interviewers", roleId], queryFn: () => api.listInterviewers(roleId) }),
        );
      }
    }
    const toTip = (t: ExtractionDraft["tips"][number]): TipState => ({
      key: crypto.randomUUID(),
      text: t.text,
      kind: t.kind,
      language: t.language ?? null,
    });
    // One group per role in the notes; no role named = one group to pick it in.
    const draftRoles = draft.roles.length ? draft.roles : [null];
    const toQuestion = (q: ExtractionDraft["questions"][number], knownPeople: Interviewer[]): QuestionState => ({
      ...emptyQuestion(),
      text: q.text,
      type: q.type,
      real: q.asked_in_real_interview,
      interviewers: interviewersFromNames(q.interviewer_names, knownPeople, q.asked_in_real_interview),
      date: q.asked_in_real_interview ? (q.date ?? "") : "",
      note: q.note ?? "",
      image: q.image_id ? { id: q.image_id, description: q.image_description } : null,
      code: q.code_snippet
        ? { text: q.code_snippet, language: q.code_language ?? "other", restored: q.code_indentation_restored }
        : null,
      followUps: q.follow_ups.slice(0, MAX_FOLLOW_UPS),
      answerTip: q.answer_tip ?? "",
      language: q.language,
    });
    // No role in the notes: every question goes to the one group, where the role is picked.
    const roleIndexOf = (q: ExtractionDraft["questions"][number]) => (draft.roles.length ? q.role_index : 0);
    const next = draftRoles.map((r, i): GroupState => {
      // A new company has no roles to pick from, so its roles are always new.
      const role: RoleState = r?.existing_id
        ? { mode: "existing", id: r.existing_id }
        : r || companyIsNew
          ? { ...newRole(r?.title ?? ""), seniority: r?.seniority ?? null }
          : { mode: "existing", id: null };
      const questions = draft.questions
        .filter((q) => roleIndexOf(q) === i)
        .map((q) => toQuestion(q, r?.existing_id ? (known.get(r.existing_id) ?? []) : []));
      return {
        ...newGroup(role, questions),
        tips: draft.tips.filter((t) => t.role_index === i).map(toTip),
        roleSuggestions: r ? [] : draft.role_suggestions,
      };
    });
    const forAllRoles = draft.questions.filter((q) => roleIndexOf(q) === null).map((q) => toQuestion(q, []));
    if (!forAllRoles.length && next.every((g) => g.questions.length === 0 && g.tips.length === 0))
      next[0].questions = [emptyQuestion()];
    setGroups(next);
    setCompanyQuestions(forAllRoles);
    setCompanyTips(draft.tips.filter((t) => t.role_index === null).map(toTip));
    setInterviewLanguage({
      value: draft.interview_language,
      source: draft.interview_language ? draft.language_source : null,
    });
    setFromFile({ name: fileName, truncated: draft.truncated });
    setUnclearNames(draft.unclear_names);
    save.reset();
    setTried(false);
  };

  // ---------- Steps: company -> roles -> questions ----------

  const companyReady = company.mode === "existing" ? Boolean(company.name) : company.confirmed;
  // A new company has no roles to compare with, so its new roles need no check.
  const groupReady = (g: GroupState) =>
    companyReady && (g.role.mode === "existing" ? Boolean(g.role.id) : g.role.confirmed && Boolean(g.role.title.trim()));
  const allReady = companyReady && groups.length > 0 && groups.every(groupReady);

  const companyCheck = useMutation({ mutationFn: (name: string) => api.checkCompany(name) });
  // New roles under a confirmed new company need no check of their own.
  const confirmNewRoles = () =>
    setGroups((gs) => gs.map((g) => ({ ...g, role: g.role.mode === "new" ? { ...g.role, confirmed: true } : newRole("", true) })));
  // The company exists after all: typed role titles are kept and checked against its roles.
  const switchToExistingCompany = (name: string) => {
    setCompany({ mode: "existing", name });
    resetRoles((g) => (g.role.mode === "new" && g.role.title.trim() ? { ...g.role, confirmed: false } : { mode: "existing", id: null }));
  };

  const confirmCompany = () => {
    if (company.mode !== "new" || !company.name.trim()) return;
    companyCheck.mutate(company.name, {
      onSuccess: (r) => {
        if (r.exact && r.match) {
          // Same name already exists: just use it.
          switchToExistingCompany(r.match.existing);
        } else if (!r.match) {
          setCompany({ ...company, confirmed: true });
          confirmNewRoles();
        }
        // Otherwise a "Did you mean …?" choice is shown.
      },
    });
  };

  // ---------- Questions: duplicate check before saving ----------

  const questionCheck = useMutation({
    mutationFn: (batches: { scope: { role_id: string } | { company: string }; questions: QuestionState[] }[]) =>
      Promise.all(
        batches.map(async (b) => ({
          ...b,
          matches: (
            await api.checkQuestions(
              b.scope,
              b.questions.map((q) => q.text),
              // Same words with different code are different questions.
              b.questions.map((q) => (q.code?.text.trim() ? q.code.text : null)),
            )
          ).matches,
        })),
      ),
  });
  const needsDecision = allQuestions.filter(
    (q) => q.check && q.check.matches.length > 0 && q.check.decision === null,
  );
  const decideByAi = (q: QuestionState): QuestionState => {
    if (!q.check || !q.check.matches.length || q.check.decision) return q;
    const best = q.check.matches[0];
    return { ...q, check: { ...q.check, decision: best.verdict.same ? { mergeInto: best.id } : "different" } };
  };
  const letAiDecide = () => {
    setCompanyQuestions((qs) => qs.map(decideByAi));
    setGroups((gs) => gs.map((g) => ({ ...g, questions: g.questions.map(decideByAi) })));
  };

  // ---------- Submit ----------

  const submit = (e: FormEvent) => {
    e.preventDefault();
    setTried(true);
    if (!allReady || allQuestions.some((q) => !q.type)) return;
    if (!hasContent) return;

    // Questions for an existing role are checked for duplicates first.
    type Batch = { scope: { role_id: string } | { company: string }; questions: QuestionState[] };
    const batches = groups.flatMap((g): Batch[] => {
      const roleId = existingRoleId(g);
      const unchecked = roleId ? filledQuestions(g).filter((q) => q.check === null) : [];
      return roleId && unchecked.length ? [{ scope: { role_id: roleId }, questions: unchecked }] : [];
    });
    // Questions for all roles are compared with every question of the company.
    const uncheckedForAll = filledCompanyQuestions.filter((q) => q.check === null);
    if (company.mode === "existing" && company.name && uncheckedForAll.length)
      batches.push({ scope: { company: company.name }, questions: uncheckedForAll });
    if (batches.length) {
      questionCheck.mutate(batches, {
        onSuccess: (results) => {
          const byKey = new Map(results.flatMap((r) => r.questions.map((q, i) => [q.key, r.matches[i] ?? []] as const)));
          const withCheck = (q: QuestionState): QuestionState =>
            byKey.has(q.key) ? { ...q, check: { matches: byKey.get(q.key)!, decision: null } } : q;
          setCompanyQuestions((qs) => qs.map(withCheck));
          setGroups((gs) =>
            gs.map((g) => ({
              ...g,
              questions: g.questions.map((q) =>
                byKey.has(q.key) ? { ...q, check: { matches: byKey.get(q.key)!, decision: null } } : q,
              ),
            })),
          );
          // Nothing to decide: save right away.
          if (results.every((r) => r.matches.every((m) => m.length === 0))) saveNow();
        },
      });
      return;
    }
    if (needsDecision.length) return;
    saveNow();
  };

  const saveNow = () => {
    const bundle: ContributionBundle = {
      company:
        company.mode === "existing"
          ? { existing: company.name! }
          : {
              new: {
                name: company.name,
                industry: orNull(company.industry),
                website: orNull(company.website),
                hq: orNull(company.hq),
                language: company.language,
              },
            },
      roles: groups.map((g) => ({
        role:
          g.role.mode === "existing"
            ? { existing_id: g.role.id! }
            : { new: { title: g.role.title, seniority: g.role.seniority, description: orNull(g.role.description) } },
        project:
          g.project.mode === "existing"
            ? { existing_id: g.project.id }
            : g.project.mode === "new"
              ? {
                  new: {
                    name: g.project.name,
                    focus: orNull(g.project.focus),
                    tech_stack: g.project.techStack.split(",").map((t) => t.trim()).filter(Boolean),
                  },
                }
              : null,
        questions: filledQuestions(g).map(toDraft),
        tips: tipsIn(g.tips),
        find_on_web: g.findOnWeb,
      })),
      company_questions: filledCompanyQuestions.map(toDraft),
      company_tips: tipsIn(companyTips),
      interview_language: interviewLanguage.value,
    };
    save.mutate(bundle);
  };

  const toDraft = (q: QuestionState): QuestionDraft => ({
          text: q.text,
          image_id: q.image?.id ?? null,
          image_description: q.image?.description ?? null,
          code_snippet: q.code?.text.trim() ? q.code.text : null,
          code_language: q.code?.text.trim() ? q.code.language : null,
          follow_ups: q.followUps.map((f) => f.trim()).filter(Boolean),
          merge_into:
            q.check?.decision && q.check.decision !== "different" ? q.check.decision.mergeInto : null,
          type: q.type!,
          difficulty: q.difficulty ? Number(q.difficulty) : null,
          asked_in_real_interview: q.real,
          interviewers: q.real ? interviewerChoices(q.interviewers) : [],
          date: q.real ? orNull(q.date) : null,
          note: q.real ? orNull(q.note) : null,
          language: q.language,
          answer_tip: orNull(q.answerTip),
  });

  const startOver = (result: ContributionResult) => {
    // Keep the (now existing) company and roles, clear the questions.
    setCompany({ mode: "existing", name: result.company.id });
    setGroups(result.roles.map((r) => newGroup({ mode: "existing", id: r.role.id }, [emptyQuestion()])));
    setCompanyTips([]);
    setCompanyQuestions([]);
    setInterviewLanguage({ value: null, source: null });
    setFromFile(null);
    setUnclearNames([]);
    setTried(false);
    save.reset();
  };

  if (save.data)
    return <SavedSummary result={save.data} next={next} onAddMore={() => startOver(save.data)} />;

  // ---------- Render ----------

  const companyOptions = [
    ...(companies.data ?? []).map((c) => ({ value: c.name, label: c.name })),
    { value: NEW, label: "+ New company…" },
  ];
  const roleOptions = [
    ...(roles.data ?? []).map((r) => ({
      value: r.id,
      label: r.seniority ? `${r.title} (${r.seniority})` : r.title,
    })),
    { value: NEW, label: "+ New role…" },
  ];
  const roleTitleOf = ({ role }: GroupState) =>
    role.mode === "new" ? role.title.trim() : (roles.data?.find((r) => r.id === role.id)?.title ?? "");
  const groupLabel = (g: GroupState, i: number) => roleTitleOf(g) || `Role ${i + 1}`;
  const tipCount = filledTips(companyTips).length + groups.reduce((n, g) => n + filledTips(g.tips).length, 0);

  return (
    <form onSubmit={submit} noValidate className="space-y-8">
      {!setup && <UploadPanel onDraft={applyDraft} />}

      {fromFile && (
        <div role="status" className="rounded-lg border border-amber-500/50 bg-amber-500/5 p-4 text-sm">
          <p className="font-medium">
            Draft from {fromFile.name}: {allQuestions.length} question{allQuestions.length === 1 ? "" : "s"}
            {groups.length > 1 && ` for ${groups.length} roles`}
            {tipCount > 0 && ` and ${tipCount} Good to know ${tipCount === 1 ? "entry" : "entries"}`} found.
            Nothing is saved yet.
          </p>
          <p className="mt-1 text-muted-foreground">
            Check everything below, fix or remove what is wrong, then approve.
            {fromFile.truncated && " The file was long, so only the first part was read."}
          </p>
          <div className="mt-3 flex flex-wrap items-end gap-3 border-t border-amber-500/30 pt-3">
            <div className="w-56">
              <Field
                label="Interview language"
                hint={
                  interviewLanguage.source === "stated"
                    ? "Stated in the text."
                    : interviewLanguage.source === "notes"
                      ? "Taken from the language of the notes."
                      : "Not found in the text."
                }
              >
                {(id) => (
                  <Choice
                    id={id}
                    value={interviewLanguage.value}
                    onChange={(v) => setInterviewLanguage({ value: v as Language | null, source: null })}
                    options={LANGUAGE_OPTIONS}
                    placeholder="Not specified"
                    emptyLabel="Not specified"
                  />
                )}
              </Field>
            </div>
            <p className="pb-2 text-xs text-muted-foreground">
              Becomes the default for roles that have no language yet.
            </p>
          </div>
          {unclearNames.map((name) => (
            <div key={name} className="mt-3 flex flex-wrap items-center gap-2 border-t border-amber-500/30 pt-3">
              <span className="mr-auto">
                Was <span className="font-medium">{name}</span> one of the interviewers?
                <span className="block text-xs text-muted-foreground">
                  {allQuestions.some((q) => q.real)
                    ? "The document mentions this person but does not say who they are. Yes adds them to every question asked in a real interview."
                    : "Interviewers can only be added to questions asked in a real interview. Tick that on the questions first."}
                </span>
              </span>
              <Button
                type="button"
                size="sm"
                disabled={!allQuestions.some((q) => q.real)}
                onClick={() => confirmInterviewer(name)}
              >
                Yes, interviewer
              </Button>
              <Button type="button" size="sm" variant="outline" onClick={() => dismissName(name)}>
                No
              </Button>
            </div>
          ))}
        </div>
      )}

      {/* ---------- Company ---------- */}
      <section className="space-y-4">
        <h2 className="text-lg font-semibold">1. Company</h2>

        <Field
          label="Company"
          required
          error={tried && !companyReady && company.mode === "existing" ? "Pick a company" : undefined}
        >
          {(id) => (
            <Choice
              id={id}
              value={company.mode === "new" ? NEW : company.name}
              onChange={(v) => {
                setCompany(v === NEW ? newCompany() : { mode: "existing", name: v });
                // A different company means its roles and projects no longer apply.
                resetRoles(() => (v === NEW ? newRole() : { mode: "existing", id: null }));
              }}
              options={companyOptions}
              placeholder={companies.isLoading ? "Loading…" : "Pick a company"}
            />
          )}
        </Field>

        {company.mode === "new" && (
          <div className="space-y-4 rounded border p-4">
            <Field
              label="New company name"
              required
              error={fieldError("company.new.name") ?? (tried && !company.name.trim() ? "Enter a name" : undefined)}
            >
              {(id, invalid) => (
                <TextInput
                  id={id}
                  invalid={invalid}
                  value={company.name}
                  onChange={(name) => {
                    setCompany({ ...company, name, confirmed: false });
                    // Keep typed/extracted role titles; they are confirmed again with the company.
                    resetRoles((g) => (g.role.mode === "new" ? { ...g.role, confirmed: false } : newRole()));
                    companyCheck.reset();
                  }}
                  maxLength={100}
                />
              )}
            </Field>
            <OptionalSection>
              <Field label="Industry" hint="Pick an existing one or type a new one." error={fieldError("company.new.industry")}>
                {(id, invalid) => (
                  <>
                    <TextInput
                      id={id}
                      invalid={invalid}
                      value={company.industry}
                      onChange={(industry) => setCompany({ ...company, industry })}
                      list={`${id}-list`}
                      maxLength={60}
                    />
                    <datalist id={`${id}-list`}>
                      {industries.data?.map((i) => <option key={i.name} value={i.name} />)}
                    </datalist>
                  </>
                )}
              </Field>
              <Field label="Website" hint="e.g. https://www.bmwgroup.com" error={fieldError("company.new.website")}>
                {(id, invalid) => (
                  <TextInput
                    id={id}
                    invalid={invalid}
                    type="url"
                    value={company.website}
                    onChange={(website) => setCompany({ ...company, website })}
                  />
                )}
              </Field>
              <Field label="Headquarters" hint="e.g. Munich, Germany" error={fieldError("company.new.hq")}>
                {(id, invalid) => (
                  <TextInput
                    id={id}
                    invalid={invalid}
                    value={company.hq}
                    onChange={(hq) => setCompany({ ...company, hq })}
                    maxLength={200}
                  />
                )}
              </Field>
              <LanguageField
                value={company.language}
                onChange={(language) => setCompany({ ...company, language })}
              />
            </OptionalSection>
            <StepConfirm
              kind="company"
              typed={company.name}
              confirmed={company.confirmed}
              pending={companyCheck.isPending}
              result={companyCheck.data}
              error={companyCheck.error}
              onCheck={confirmCompany}
              onSame={(m) => {
                switchToExistingCompany(m.existing);
                companyCheck.reset();
              }}
              onDifferent={() => {
                setCompany({ ...company, confirmed: true });
                confirmNewRoles();
                companyCheck.reset();
              }}
            />
          </div>
        )}

        {companyReady && (
          <div className="space-y-2">
            <h3 className="font-medium">
              Good to know about {company.mode === "existing" ? company.name : company.name.trim()}{" "}
              <span className="font-normal text-muted-foreground">(optional)</span>
            </h3>
            <p className="text-sm text-muted-foreground">
              Things that help anyone interviewing here, for any role, e.g. &ldquo;Be there 5 minutes
              early&rdquo; or &ldquo;Mostly a culture-fit conversation&rdquo;. Shown before practice and
              interviews. No names of people.
            </p>
            <GoodToKnowEditor
              tips={companyTips}
              onChange={setCompanyTips}
              fieldError={(i) => fieldError(`company_tips.${i}.text`)}
            />
          </div>
        )}
      </section>

      {companyReady && !setup && (companyQuestions.length > 0 || groups.length > 1) && (
        <section className="space-y-4" aria-label="Questions for all roles">
          <h2 className="text-lg font-semibold">
            Questions for all roles at {company.mode === "existing" ? company.name : company.name.trim()}
          </h2>
          <p className="text-sm text-muted-foreground">
            Asked in every interview there, whatever the role (e.g. &ldquo;How long have you been at Reply?&rdquo;).
            Saved once and used for every role.
          </p>
          {companyQuestions.map((q, index) => (
            <QuestionEditor
              key={q.key}
              index={index}
              question={q}
              onChange={(patch) =>
                setCompanyQuestions((qs) =>
                  qs.map((x) =>
                    x.key !== q.key
                      ? x
                      : {
                          ...x,
                          ...patch,
                          ...(("text" in patch && patch.text !== x.text) || ("code" in patch && patch.code?.text !== x.code?.text)
                            ? { check: null }
                            : {}),
                        },
                  ),
                )
              }
              onRemove={() => setCompanyQuestions((qs) => qs.filter((x) => x.key !== q.key))}
              moveTargets={groups.map((g, i) => ({ value: g.key, label: groupLabel(g, i) }))}
              onMove={(toKey) => moveQuestion(q.key, toKey)}
              interviewerOptions={[]}
              canPickInterviewer={false}
              tried={tried}
              fieldError={(field) => {
                const position = filledCompanyQuestions.indexOf(q);
                return position >= 0 ? fieldError(`company_questions.${position}.${field}`) : undefined;
              }}
            />
          ))}
          <Button type="button" variant="outline" onClick={() => setCompanyQuestions((qs) => [...qs, emptyQuestion()])}>
            + Add a question for all roles
          </Button>
        </section>
      )}

      {/* ---------- Roles ---------- */}
      {groups.map((g, i) => (
        <RoleGroupSection
          key={g.key}
          number={i + 2}
          group={g}
          groupCount={groups.length}
          moveTargets={[
            { value: ALL_ROLES, label: "All roles" },
            ...groups.filter((o) => o.key !== g.key).map((o) => ({ value: o.key, label: groupLabel(o, groups.indexOf(o)) })),
          ]}
          company={company}
          companyReady={companyReady}
          ready={groupReady(g)}
          roleOptions={roleOptions}
          setup={setup}
          tried={tried}
          update={(patch) => updateGroup(g.key, patch)}
          onRemove={() => setGroups((gs) => gs.filter((o) => o.key !== g.key))}
          onMoveQuestion={moveQuestion}
          fieldError={(path) => fieldError(`roles.${i}.${path}`)}
        />
      ))}

      {!setup && companyReady && groups.length < MAX_ROLE_GROUPS && (
        <Button type="button" variant="outline" onClick={addGroup}>
          + Add another role
        </Button>
      )}

      <div className="space-y-2">
        {needsDecision.length > 0 && (
          <div className="flex flex-wrap items-center gap-3 rounded-lg border border-amber-500/50 bg-amber-500/5 p-3 text-sm">
            <span>
              {needsDecision.length} question{needsDecision.length === 1 ? " looks" : "s look"} like
              existing ones. Decide for each above, or:
            </span>
            <Button type="button" size="sm" variant="outline" onClick={letAiDecide}>
              Let the AI decide for all
            </Button>
          </div>
        )}
        {tried && !hasContent && (
          <p className="text-sm text-destructive">
            Nothing to save yet: add a question or a Good to know entry, or choose a new company or role.
          </p>
        )}
        {tried && groups.length === 0 && <p className="text-sm text-destructive">Add at least one role.</p>}
        {bundleError && <p className="text-sm text-destructive">{bundleError}</p>}
        {requestError && <p className="text-sm text-destructive">{requestError}</p>}
        {questionCheck.error && (
          <p className="text-sm text-destructive">Could not check for duplicates. Please try again.</p>
        )}
        <Button
          type="submit"
          disabled={!allReady || save.isPending || questionCheck.isPending || needsDecision.length > 0}
        >
          {questionCheck.isPending
            ? "Checking for duplicates…"
            : save.isPending
              ? "Saving…"
              : needsDecision.length > 0
                ? `Decide ${needsDecision.length} match${needsDecision.length === 1 ? "" : "es"} first`
                : setup
                  ? next
                    ? `Save and continue to ${next}`
                    : "Save"
                  : fromFile
                    ? "Check and approve"
                    : "Check and save"}
        </Button>
      </div>
    </form>
  );
}

// ---------- One role: role, project, questions, Good to know ----------

function RoleGroupSection({
  number,
  group: g,
  groupCount,
  moveTargets,
  company,
  companyReady,
  ready,
  roleOptions,
  setup,
  tried,
  update,
  onRemove,
  onMoveQuestion,
  fieldError,
}: {
  number: number;
  group: GroupState;
  groupCount: number;
  /** The other roles of this submission, to move a question there. */
  moveTargets: { value: string; label: string }[];
  company: CompanyState;
  companyReady: boolean;
  ready: boolean;
  roleOptions: { value: string; label: string }[];
  setup: boolean;
  tried: boolean;
  update: (patch: (g: GroupState) => Partial<GroupState>) => void;
  onRemove: () => void;
  onMoveQuestion: (questionKey: string, toGroupKey: string) => void;
  fieldError: (path: string) => string | undefined;
}) {
  const role = g.role;
  const project = g.project;
  const existingRole = existingRoleId(g);
  const projects = useQuery({
    queryKey: ["projects", existingRole],
    queryFn: () => api.listProjects(existingRole!),
    enabled: Boolean(existingRole),
  });
  const interviewers = useQuery({
    queryKey: ["interviewers", existingRole],
    queryFn: () => api.listInterviewers(existingRole!),
    enabled: Boolean(existingRole),
  });
  const roleCheck = useMutation({
    mutationFn: ({ company, title }: { company: string; title: string }) => api.checkRole(company, title),
  });

  const setRole = (next: RoleState) =>
    update((cur) => ({
      role: next,
      project: { mode: "none" },
      // Duplicates are checked per role: a different role means a new check.
      questions: cur.questions.map((q) => ({ ...q, check: null })),
    }));
  const setProject = (next: ProjectState) => update(() => ({ project: next }));
  const confirmRole = () => {
    if (role.mode !== "new" || !role.title.trim() || company.mode !== "existing" || !company.name) return;
    roleCheck.mutate(
      { company: company.name, title: role.title },
      {
        onSuccess: (r) => {
          if (r.exact && r.match) setRole({ mode: "existing", id: r.match.existing });
          else if (!r.match) setRole({ ...role, confirmed: true });
        },
      },
    );
  };

  const updateQuestion = (key: string, patch: Partial<QuestionState>) =>
    update((cur) => ({
      questions: cur.questions.map((q) =>
        q.key !== key
          ? q
          : // New wording or new code needs a new duplicate check.
            {
              ...q,
              ...patch,
              ...(("text" in patch && patch.text !== q.text) || ("code" in patch && patch.code?.text !== q.code?.text)
                ? { check: null }
                : {}),
            },
      ),
    }));
  const removeQuestion = (key: string) =>
    update((cur) => ({
      // A single role must keep one card (unless questions are optional); with
      // several roles, a role can be left with Good to know entries only.
      questions:
        cur.questions.length > 1 || setup || groupCount > 1
          ? cur.questions.filter((q) => q.key !== key)
          : [emptyQuestion()],
    }));
  const filled = filledQuestions(g);
  const projectOptions = [
    ...(projects.data ?? []).map((p) => ({ value: p.id, label: p.name })),
    { value: NEW, label: "+ New project…" },
  ];
  const roleName = role.mode === "new" ? role.title.trim() : roleOptions.find((o) => o.value === role.id)?.label;

  return (
    <section className="space-y-4" aria-label={`Role ${number - 1}`}>
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">
          {number}. {groupCount > 1 ? (roleName ? `Role: ${roleName}` : `Role ${number - 1}`) : "Role and questions"}
          {setup && " (questions optional)"}
        </h2>
        {groupCount > 1 && (
          <Button type="button" size="sm" variant="ghost" onClick={onRemove}>
            Remove this role
          </Button>
        )}
      </div>

      {company.mode === "existing" && company.name && (
        <Field label="Role" required error={tried && !ready && role.mode === "existing" ? "Pick a role" : undefined}>
          {(id) => (
            <Choice
              id={id}
              value={role.mode === "new" ? NEW : role.id}
              onChange={(v) => setRole(v === NEW ? newRole() : { mode: "existing", id: v })}
              options={roleOptions}
              placeholder="Pick a role"
            />
          )}
        </Field>
      )}

      {g.roleSuggestions.length > 0 && (role.mode === "existing" ? !role.id : !role.title.trim()) && (
        <div role="status" className="rounded border border-amber-500/50 bg-amber-500/5 p-3 text-sm">
          <p>The document does not say the role. Based on the questions it could be:</p>
          <div className="mt-2 flex flex-wrap gap-2">
            {g.roleSuggestions.map((s) => (
              <Button
                key={s.title}
                type="button"
                size="sm"
                variant="outline"
                title={s.reason}
                onClick={() => setRole(s.existing_role_id ? { mode: "existing", id: s.existing_role_id } : newRole(s.title))}
              >
                {s.title}
                {s.existing_role_id && <span className="text-xs text-muted-foreground">existing</span>}
              </Button>
            ))}
          </div>
          <ul className="mt-2 space-y-0.5 text-xs text-muted-foreground">
            {g.roleSuggestions.map((s) => (
              <li key={s.title}>
                <span className="font-medium">{s.title}:</span> {s.reason}
              </li>
            ))}
          </ul>
        </div>
      )}

      {role.mode === "new" && companyReady && (
        <div className="space-y-4 rounded border p-4">
          <Field
            label="New role title"
            required
            hint="e.g. Data Engineer"
            error={fieldError("role.new.title") ?? (tried && !role.title.trim() ? "Enter a title" : undefined)}
          >
            {(id, invalid) => (
              <TextInput
                id={id}
                invalid={invalid}
                value={role.title}
                onChange={(title) => {
                  // Under an existing company a changed title must be checked again.
                  setRole({ ...role, title, confirmed: company.mode === "new" });
                  roleCheck.reset();
                }}
                maxLength={100}
              />
            )}
          </Field>
          <OptionalSection>
            <Field label="Seniority">
              {(id) => (
                <Choice
                  id={id}
                  value={role.seniority}
                  onChange={(v) => setRole({ ...role, seniority: v as Seniority | null })}
                  options={SENIORITIES.map((s) => ({ value: s, label: s }))}
                  placeholder="Not specified"
                  emptyLabel="Not specified"
                />
              )}
            </Field>
            <Field label="Description" error={fieldError("role.new.description")}>
              {(id, invalid) => (
                <TextArea
                  id={id}
                  invalid={invalid}
                  value={role.description}
                  onChange={(description) => setRole({ ...role, description })}
                  maxLength={2000}
                />
              )}
            </Field>
          </OptionalSection>
          {company.mode === "existing" && (
            <StepConfirm
              kind="role"
              typed={role.title}
              confirmed={role.confirmed}
              pending={roleCheck.isPending}
              result={roleCheck.data}
              error={roleCheck.error}
              onCheck={confirmRole}
              onSame={(m) => {
                setRole({ mode: "existing", id: m.existing });
                roleCheck.reset();
              }}
              onDifferent={() => {
                setRole({ ...role, confirmed: true });
                roleCheck.reset();
              }}
            />
          )}
        </div>
      )}

      {ready && (
        <OptionalSection>
          <Field label="Project" hint="If the questions were about a specific project.">
            {(id) => (
              <Choice
                id={id}
                value={project.mode === "none" ? null : project.mode === "new" ? NEW : project.id}
                onChange={(v) =>
                  setProject(
                    v === null
                      ? { mode: "none" }
                      : v === NEW
                        ? { mode: "new", name: "", focus: "", techStack: "" }
                        : { mode: "existing", id: v },
                  )
                }
                options={role.mode === "new" ? [{ value: NEW, label: "+ New project…" }] : projectOptions}
                placeholder="Whole role"
                emptyLabel="Whole role"
              />
            )}
          </Field>
          {project.mode === "new" && (
            <>
              <Field label="New project name" required error={fieldError("project.new.name")}>
                {(id, invalid) => (
                  <TextInput
                    id={id}
                    invalid={invalid}
                    value={project.name}
                    onChange={(name) => setProject({ ...project, name })}
                    maxLength={100}
                  />
                )}
              </Field>
              <Field label="Focus" error={fieldError("project.new.focus")}>
                {(id, invalid) => (
                  <TextInput
                    id={id}
                    invalid={invalid}
                    value={project.focus}
                    onChange={(focus) => setProject({ ...project, focus })}
                    maxLength={200}
                  />
                )}
              </Field>
              <Field label="Tech stack" hint="Comma separated, e.g. Python, Azure, Terraform">
                {(id, invalid) => (
                  <TextInput
                    id={id}
                    invalid={invalid}
                    value={project.techStack}
                    onChange={(techStack) => setProject({ ...project, techStack })}
                  />
                )}
              </Field>
            </>
          )}
        </OptionalSection>
      )}

      {ready && (
        <AvailabilityPreview
          params={
            role.mode === "existing" && role.id
              ? { role_id: role.id }
              : {
                  company: company.mode === "existing" ? (company.name ?? "") : company.name,
                  role_title: role.mode === "new" ? role.title : "",
                  industry: company.mode === "new" ? company.industry || null : null,
                }
          }
          webSearch={g.findOnWeb}
        />
      )}

      {!ready ? (
        <p className="rounded border border-dashed p-4 text-sm text-muted-foreground">
          Choose or confirm the company and role first.
        </p>
      ) : (
        <>
          {setup && (
            <>
              <WebSearchOption checked={g.findOnWeb} onChange={(findOnWeb) => update(() => ({ findOnWeb }))} setup />
              <p className="text-sm text-muted-foreground">
                Common questions for the same job at other companies are added automatically
                when there are not enough of your own.
              </p>
            </>
          )}
          <h3 className="font-medium">Questions{setup || groupCount > 1 ? " (optional)" : ""}</h3>
          {g.questions.map((q, index) => (
            <QuestionEditor
              key={q.key}
              index={index}
              question={q}
              onChange={(patch) => updateQuestion(q.key, patch)}
              onRemove={() => removeQuestion(q.key)}
              moveTargets={moveTargets}
              onMove={(toKey) => onMoveQuestion(q.key, toKey)}
              interviewerOptions={(interviewers.data ?? []).map((iv) => ({ value: iv.id, label: iv.name }))}
              canPickInterviewer={Boolean(existingRole)}
              tried={tried}
              fieldError={(field) => {
                const position = filled.indexOf(q);
                return position >= 0 ? fieldError(`questions.${position}.${field}`) : undefined;
              }}
            />
          ))}
          <Button
            type="button"
            variant="outline"
            onClick={() => update((cur) => ({ questions: [...cur.questions, emptyQuestion()] }))}
          >
            {g.questions.length === 0 ? "+ Add a question" : "+ Add another question"}
          </Button>

          {!setup && (
            <WebSearchOption checked={g.findOnWeb} onChange={(findOnWeb) => update(() => ({ findOnWeb }))} setup={false} />
          )}

          <div className="space-y-2">
            <h3 className="font-medium">
              Good to know for this role <span className="font-normal text-muted-foreground">(optional)</span>
            </h3>
            <p className="text-sm text-muted-foreground">
              e.g. &ldquo;They go deep on Kafka&rdquo; or &ldquo;Second round is a live coding test&rdquo;.
              Shown before practice and interviews for this role. No names of people.
            </p>
            <GoodToKnowEditor
              tips={g.tips}
              onChange={(tips) => update(() => ({ tips }))}
              fieldError={(i) => fieldError(`tips.${i}.text`)}
            />
          </div>
        </>
      )}
    </section>
  );
}

/** Good to know entries: kind and text, one per row. */
function GoodToKnowEditor({
  tips,
  onChange,
  fieldError,
}: {
  tips: TipState[];
  onChange: (tips: TipState[]) => void;
  /** Error for the n-th filled entry, as the API numbers them. */
  fieldError: (index: number) => string | undefined;
}) {
  const set = (key: string, patch: Partial<TipState>) => onChange(tips.map((t) => (t.key === key ? { ...t, ...patch } : t)));
  const filled = filledTips(tips);
  return (
    <div className="space-y-2">
      {tips.map((t, i) => (
        <div key={t.key} className="flex flex-wrap items-start gap-2 sm:flex-nowrap">
          <div className="w-full shrink-0 sm:w-44">
            <Field label={`Kind of entry ${i + 1}`} hideLabel>
              {(id) => (
                <Choice
                  id={id}
                  value={t.kind}
                  onChange={(v) => v && set(t.key, { kind: v as TipKind })}
                  options={Object.entries(TIP_KINDS).map(([value, label]) => ({ value, label }))}
                  placeholder="Kind"
                />
              )}
            </Field>
          </div>
          <div className="min-w-0 flex-1">
            <Field
              label={`Entry ${i + 1}`}
              hideLabel
              error={filled.indexOf(t) >= 0 ? fieldError(filled.indexOf(t)) : undefined}
            >
              {(id, invalid) => (
                <TextInput
                  id={id}
                  invalid={invalid}
                  value={t.text}
                  onChange={(text) => set(t.key, { text })}
                  maxLength={300}
                  placeholder="e.g. Be there 5 minutes early"
                />
              )}
            </Field>
          </div>
          <Button
            type="button"
            size="icon-sm"
            variant="ghost"
            onClick={() => onChange(tips.filter((x) => x.key !== t.key))}
            aria-label={`Remove entry ${i + 1}`}
          >
            <X className="size-4" />
          </Button>
        </div>
      ))}
      {tips.length < MAX_TIPS && (
        <Button type="button" size="sm" variant="outline" onClick={() => onChange([...tips, newTip()])}>
          + Add an entry
        </Button>
      )}
    </div>
  );
}

// ---------- Question card ----------

function QuestionEditor({
  index,
  question: q,
  onChange,
  onRemove,
  moveTargets,
  onMove,
  interviewerOptions,
  canPickInterviewer,
  tried,
  fieldError,
}: {
  index: number;
  question: QuestionState;
  onChange: (patch: Partial<QuestionState>) => void;
  onRemove: () => void;
  /** Other roles of the submission; empty = only one role. */
  moveTargets: { value: string; label: string }[];
  onMove: (groupKey: string) => void;
  interviewerOptions: { value: string; label: string }[];
  canPickInterviewer: boolean;
  tried: boolean;
  fieldError: (field: string) => string | undefined;
}) {
  const typeMissing = tried && q.text.trim() && !q.type;
  return (
    <div className="space-y-4 rounded-lg border bg-card p-4">
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-muted-foreground">Question {index + 1}</span>
        <div className="flex items-center gap-1">
          {moveTargets.length > 0 && (
            <select
              aria-label={`Move question ${index + 1} to another role`}
              value=""
              onChange={(e) => e.target.value && onMove(e.target.value)}
              className="h-8 rounded border bg-background px-2 text-sm"
            >
              <option value="">Move to role…</option>
              {moveTargets.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </select>
          )}
          <Button type="button" size="sm" variant="ghost" onClick={onRemove} aria-label={`Remove question ${index + 1}`}>
            Remove
          </Button>
        </div>
      </div>

      {q.check && q.check.matches.length > 0 && (
        <DuplicateReview
          check={q.check}
          onDecide={(decision) => onChange({ check: { ...q.check!, decision } })}
        />
      )}

      <Field label="Question" required error={fieldError("text")}>
        {(id, invalid) => (
          <TextArea
            id={id}
            invalid={invalid}
            value={q.text}
            onChange={(text) => onChange({ text })}
            maxLength={1000}
            placeholder="Write it the way the interviewer asked it."
          />
        )}
      </Field>

      <QuestionImageField
        image={q.image}
        questionText={q.text}
        onChange={(image) => onChange({ image })}
      />

      <QuestionCodeField code={q.code} onChange={(code) => onChange({ code })} error={fieldError("code_snippet")} />

      <FollowUpsField
        followUps={q.followUps}
        onChange={(followUps) => onChange({ followUps })}
        fieldError={fieldError}
      />

      <Field
        label="How to answer it"
        hint="Optional advice for colleagues, e.g. answer honestly, but don't stress that you are new."
        error={fieldError("answer_tip")}
      >
        {(id, invalid) => (
          <TextInput
            id={id}
            invalid={invalid}
            value={q.answerTip}
            onChange={(answerTip) => onChange({ answerTip })}
            maxLength={300}
          />
        )}
      </Field>

      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Type" required error={fieldError("type") ?? (typeMissing ? "Pick a type" : undefined)}>
          {(id) => (
            <Choice
              id={id}
              value={q.type}
              onChange={(v) => onChange({ type: v as QuestionType | null })}
              options={Object.entries(QUESTION_TYPES).map(([value, label]) => ({ value, label }))}
              placeholder="Pick a type"
            />
          )}
        </Field>
        <Field label="Difficulty">
          {(id) => (
            <Choice
              id={id}
              value={q.difficulty}
              onChange={(difficulty) => onChange({ difficulty })}
              options={["1", "2", "3", "4", "5"].map((d) => ({
                value: d,
                label: `${d}${d === "1" ? " (easy)" : d === "5" ? " (hard)" : ""}`,
              }))}
              placeholder="Not specified"
              emptyLabel="Not specified"
            />
          )}
        </Field>
      </div>

      <label className="flex items-start gap-2 text-sm">
        <input
          type="checkbox"
          checked={q.real}
          onChange={(e) => onChange({ real: e.target.checked })}
          className="mt-0.5"
        />
        <span>
          <span className="font-medium">I was asked this in a real interview</span>
          <span className="block text-muted-foreground">
            Questions from real interviews are ranked first.
          </span>
        </span>
      </label>

      {q.real && (
        <div className="space-y-4 rounded border p-3">
          <InterviewerRows
            rows={q.interviewers}
            onChange={(interviewers) => onChange({ interviewers })}
            options={interviewerOptions}
            canPick={canPickInterviewer}
            fieldError={fieldError}
          />
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="When" error={fieldError("date")}>
              {(id, invalid) => (
                <TextInput
                  id={id}
                  invalid={invalid}
                  type="date"
                  value={q.date}
                  onChange={(date) => onChange({ date })}
                  max={new Date().toISOString().slice(0, 10)}
                />
              )}
            </Field>
            <Field label="Note" hint="e.g. second round" error={fieldError("note")}>
              {(id, invalid) => (
                <TextInput id={id} invalid={invalid} value={q.note} onChange={(note) => onChange({ note })} maxLength={200} />
              )}
            </Field>
          </div>
        </div>
      )}
    </div>
  );
}

/** Questions asked right after the main one, in order (e.g. more about the same plot). */
function FollowUpsField({
  followUps,
  onChange,
  fieldError,
}: {
  followUps: string[];
  onChange: (followUps: string[]) => void;
  fieldError: (field: string) => string | undefined;
}) {
  const set = (i: number, text: string) => onChange(followUps.map((f, j) => (j === i ? text : f)));
  const move = (i: number, by: -1 | 1) => {
    const next = [...followUps];
    [next[i], next[i + by]] = [next[i + by], next[i]];
    onChange(next);
  };

  return (
    <div className="space-y-2">
      {followUps.length > 0 && (
        <p className="text-sm font-medium">
          Follow-up questions{" "}
          <span className="font-normal text-muted-foreground">
            Asked right after this question, in this order. They share its image.
          </span>
        </p>
      )}
      {followUps.map((text, i) => (
        <div key={i} className="flex items-start gap-2">
          <span className="mt-2 w-5 shrink-0 text-right text-sm text-muted-foreground">{i + 1}.</span>
          <div className="min-w-0 flex-1">
            <Field label={`Follow-up ${i + 1}`} hideLabel error={fieldError(`follow_ups.${i}`)}>
              {(id, invalid) => (
                <TextInput
                  id={id}
                  invalid={invalid}
                  value={text}
                  onChange={(v) => set(i, v)}
                  maxLength={1000}
                  placeholder="e.g. And what would explain the drop in March?"
                />
              )}
            </Field>
          </div>
          <div className="flex shrink-0">
            <Button type="button" size="icon-sm" variant="ghost" disabled={i === 0} onClick={() => move(i, -1)} aria-label={`Move follow-up ${i + 1} up`}>
              <ArrowUp className="size-4" />
            </Button>
            <Button type="button" size="icon-sm" variant="ghost" disabled={i === followUps.length - 1} onClick={() => move(i, 1)} aria-label={`Move follow-up ${i + 1} down`}>
              <ArrowDown className="size-4" />
            </Button>
            <Button type="button" size="icon-sm" variant="ghost" onClick={() => onChange(followUps.filter((_, j) => j !== i))} aria-label={`Remove follow-up ${i + 1}`}>
              <X className="size-4" />
            </Button>
          </div>
        </div>
      ))}
      {followUps.length < MAX_FOLLOW_UPS && (
        <Button type="button" size="sm" variant="outline" onClick={() => onChange([...followUps, ""])}>
          + Add a follow-up question
        </Button>
      )}
    </div>
  );
}

/** Who asked the question: one person, or up to three asking together as a panel. */
function InterviewerRows({
  rows,
  onChange,
  options,
  canPick,
  fieldError,
}: {
  rows: InterviewerState[];
  onChange: (rows: InterviewerState[]) => void;
  options: { value: string; label: string }[];
  canPick: boolean;
  fieldError: (field: string) => string | undefined;
}) {
  const setRow = (i: number, row: InterviewerState) => onChange(rows.map((r, j) => (j === i ? row : r)));
  const removeRow = (i: number) => {
    const rest = rows.filter((_, j) => j !== i);
    onChange(rest.length ? rest : [{ mode: "none" }]);
  };
  // Someone picked in one row is not offered again in another.
  const pickedElsewhere = (i: number) =>
    new Set(rows.flatMap((r, j) => (j !== i && r.mode === "existing" ? [r.id] : [])));

  return (
    <div className="space-y-2">
      {rows.map((row, i) => (
        <div key={i} className="flex items-end gap-2">
          <div className="min-w-0 flex-1">
            <Field
              label={rows.length > 1 ? `Interviewer ${i + 1}` : "Interviewer"}
              hint={i === 0 ? "Optional" : undefined}
            >
              {(id) =>
                canPick && row.mode !== "new" ? (
                  <Choice
                    id={id}
                    value={row.mode === "existing" ? row.id : null}
                    onChange={(v) =>
                      setRow(i, v === null ? { mode: "none" } : v === NEW ? { mode: "new", name: "" } : { mode: "existing", id: v })
                    }
                    options={[
                      ...options.filter((o) => !pickedElsewhere(i).has(o.value)),
                      { value: NEW, label: "+ New interviewer…" },
                    ]}
                    placeholder="Not specified"
                    emptyLabel="Not specified"
                  />
                ) : (
                  <TextInput
                    id={id}
                    invalid={Boolean(fieldError(`interviewers.${i}.new_name`))}
                    value={row.mode === "new" ? row.name : ""}
                    onChange={(name) =>
                      setRow(i, name || !canPick ? { mode: "new", name } : { mode: "none" })
                    }
                    placeholder="Name"
                    maxLength={100}
                  />
                )
              }
            </Field>
          </div>
          {rows.length > 1 && (
            <Button
              type="button"
              size="sm"
              variant="ghost"
              onClick={() => removeRow(i)}
              aria-label={`Remove interviewer ${i + 1}`}
            >
              Remove
            </Button>
          )}
        </div>
      ))}
      {rows.length < MAX_INTERVIEWERS && rows[rows.length - 1]?.mode !== "none" && (
        <Button
          type="button"
          size="sm"
          variant="outline"
          onClick={() => onChange([...rows, canPick ? { mode: "none" } : { mode: "new", name: "" }])}
        >
          + Add another interviewer
        </Button>
      )}
    </div>
  );
}

/** Optional image for a question, e.g. a chart the candidate has to describe. */
/** Optional code shown with a question, e.g. "Can you explain the following function?" */
function QuestionCodeField({
  code,
  onChange,
  error,
}: {
  code: QuestionState["code"];
  onChange: (code: QuestionState["code"]) => void;
  error?: string;
}) {
  if (!code) {
    return (
      <div className="flex flex-wrap items-center gap-3">
        <Button
          type="button"
          size="sm"
          variant="outline"
          onClick={() => onChange({ text: "", language: "python", restored: false })}
        >
          <Code className="size-4" />
          Add code
        </Button>
        <span className="text-xs text-muted-foreground">
          For questions that show code, e.g. &ldquo;What does this function return?&rdquo;
        </span>
      </div>
    );
  }
  return (
    <div className="space-y-2 rounded border p-3">
      <div className="flex flex-wrap items-end gap-3">
        <div className="w-48">
          <Field label="Code language">
            {(id) => (
              <Choice
                id={id}
                value={code.language}
                onChange={(v) => v && onChange({ ...code, language: v as CodeLanguage })}
                options={Object.entries(CODE_LANGUAGES).map(([value, label]) => ({ value, label }))}
                placeholder="Language"
              />
            )}
          </Field>
        </div>
        <Button type="button" size="sm" variant="ghost" className="ml-auto" onClick={() => onChange(null)}>
          Remove code
        </Button>
      </div>
      {code.restored && (
        <div role="status" className="flex flex-wrap items-center gap-2 rounded border border-amber-500/50 bg-amber-500/5 p-2 text-sm">
          <span className="mr-auto">
            Indentation was restored, please check. The document had lost it, so it was rebuilt.
          </span>
          <Button type="button" size="sm" variant="outline" onClick={() => onChange({ ...code, restored: false })}>
            Looks right
          </Button>
        </div>
      )}
      <Field label="Code" hint="Shown to the candidate as it is. Max 4000 characters, 120 lines." error={error}>
        {(id, invalid) => (
          <TextArea
            id={id}
            invalid={invalid}
            value={code.text}
            // Editing it counts as checking it.
            onChange={(text) => onChange({ ...code, text, restored: false })}
            maxLength={4000}
            rows={Math.min(16, Math.max(6, code.text.split("\n").length + 1))}
            spellCheck={false}
            wrap="off"
            className="font-mono text-sm"
            placeholder={"def f(n):\n    ..."}
          />
        )}
      </Field>
    </div>
  );
}

function QuestionImageField({
  image,
  questionText,
  onChange,
}: {
  image: QuestionState["image"];
  questionText: string;
  onChange: (image: QuestionState["image"]) => void;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const upload = useMutation({
    mutationFn: (file: File) => api.uploadImage(file, questionText),
    onSuccess: (img) => onChange({ id: img.image_id, description: img.description }),
  });

  if (image) {
    return (
      <div className="space-y-2">
        <QuestionImage imageId={image.id} description={image.description} className="max-h-48" />
        {image.description && (
          <p className="text-xs text-muted-foreground">
            What the AI interviewer knows about it: {image.description}
          </p>
        )}
        <Button type="button" size="sm" variant="ghost" onClick={() => onChange(null)}>
          Remove image
        </Button>
      </div>
    );
  }
  return (
    <div className="flex flex-wrap items-center gap-3">
      <input
        ref={inputRef}
        type="file"
        accept="image/png,image/jpeg,image/webp,image/gif"
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0];
          e.target.value = ""; // the same file can be picked again after an error
          if (file) upload.mutate(file);
        }}
      />
      <Button
        type="button"
        size="sm"
        variant="outline"
        disabled={upload.isPending}
        onClick={() => inputRef.current?.click()}
      >
        {upload.isPending ? <Loader2 className="size-4 animate-spin" /> : <ImagePlus className="size-4" />}
        {upload.isPending ? "Uploading…" : "Add image"}
      </Button>
      <span className="text-xs text-muted-foreground">
        {upload.error ? (
          <span className="text-destructive">{upload.error.message}</span>
        ) : (
          "For questions about a chart, table or diagram. PNG, JPEG, WebP or GIF, up to 5 MB."
        )}
      </span>
    </div>
  );
}

// ---------- Upload ----------

function UploadPanel({ onDraft }: { onDraft: (draft: ExtractionDraft, source: string) => Promise<void> }) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [pasting, setPasting] = useState(false);
  const [recording, setRecording] = useState(false);
  const [text, setText] = useState("");
  const fromFile = useMutation({ mutationFn: (file: File) => api.extractContribution(file) });
  const fromText = useMutation({ mutationFn: (t: string) => api.extractContributionText(t) });
  const busy = fromFile.isPending || fromText.isPending;

  const pick = (file: File | undefined) => {
    if (!file) return;
    fromText.reset();
    fromFile.mutate(file, { onSuccess: (draft) => onDraft(draft, file.name) });
  };
  const readText = () => {
    fromFile.reset();
    fromText.mutate(text, {
      onSuccess: (draft) => {
        void onDraft(draft, "your pasted text");
        setPasting(false);
        setText("");
      },
    });
  };

  const err = fromFile.error ?? fromText.error;
  const error =
    err instanceof ApiError
      ? Array.isArray((err.body as { detail?: unknown })?.detail)
        ? "Paste at least a few sentences."
        : ((err.body as { detail?: string })?.detail ?? err.message)
      : err?.message;

  return (
    <section className="rounded-lg border border-dashed p-4">
      <h2 className="font-medium">Have interview notes or a question list?</h2>
      <p className="mt-1 text-sm text-muted-foreground">
        Upload a file, paste the text, or just say what you remember. We read the questions out of it and fill in the form
        below for you to check. Nothing is saved until you approve. The file itself is not
        stored; only images that a question refers to (e.g. a chart) are kept, privately.
      </p>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.docx,.pptx,.csv,.txt"
          className="sr-only"
          onChange={(e) => {
            pick(e.target.files?.[0]);
            e.target.value = ""; // allow re-uploading the same file
          }}
        />
        <Button type="button" variant="outline" disabled={busy} onClick={() => inputRef.current?.click()}>
          {fromFile.isPending ? "Reading file…" : "Upload a file"}
        </Button>
        <Button
          type="button"
          variant="outline"
          disabled={busy}
          onClick={() => {
            setPasting((p) => !p);
            setRecording(false);
          }}
        >
          {pasting ? "Cancel" : "Paste text"}
        </Button>
        <Button
          type="button"
          variant="outline"
          disabled={busy}
          onClick={() => {
            setRecording((r) => !r);
            setPasting(false);
          }}
        >
          {recording ? "Close recording" : "Record from memory"}
        </Button>
        {busy && <span className="text-sm text-muted-foreground">This can take up to a minute.</span>}
      </div>
      {pasting && (
        <div className="mt-3 space-y-2">
          <textarea
            aria-label="Interview notes"
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={6}
            maxLength={60000}
            placeholder="e.g. 'Second round at BMW for ML Engineer. Lisa asked how I would monitor drift, then why automotive…'"
            className="w-full resize-y rounded border bg-background p-3 text-sm"
          />
          <Button type="button" disabled={busy || text.trim().length < 20} onClick={readText}>
            {fromText.isPending ? "Reading text…" : "Read questions from text"}
          </Button>
        </div>
      )}
      {recording && <VoiceNotes onDraft={onDraft} />}
      {error && <p className="mt-2 text-sm text-destructive">{error}</p>}
    </section>
  );
}

// ---------- After saving ----------

function SavedSummary({
  result,
  next,
  onAddMore,
}: {
  result: ContributionResult;
  next: NextStep | null;
  onAddMore: () => void;
}) {
  // "Continue" goes to the first role; while its web search runs it waits (with a
  // spinner), and a link lets people go on anyway: the search keeps running.
  const first = result.roles[0];
  const research = useResearchJob(first.research_job_id);
  const searching = Boolean(first.research_job_id) && (!research.data || research.data.status === "running");
  const roleHref = `${enc(result.company.id)}/${enc(first.role.id)}`;
  const createdBits = [
    result.company.created && `the company ${result.company.name}`,
    ...result.roles.flatMap((r) => [
      r.role.created && `the role ${r.role.name}`,
      r.project?.created && `the project ${r.project.name}`,
    ]),
  ].filter(Boolean);
  const tips = result.tips_added + result.tips_merged;

  return (
    <div role="status" className="space-y-4 rounded-lg border border-green-600/40 bg-green-600/5 p-5">
      <h2 className="text-lg font-semibold">Saved</h2>
      <ul className="list-disc space-y-1 pl-5 text-sm">
        {result.roles.map((r) => {
          const created = r.questions_created.length;
          const merged = r.questions_merged;
          return (
            <li key={r.role.id}>
              {created} new question{created === 1 ? "" : "s"} for {r.role.name} at {result.company.name}.
              {merged.length > 0 && (
                <>
                  {" "}
                  {merged.length} matched existing question{merged.length === 1 ? "" : "s"} and{" "}
                  {merged.length === 1 ? "was" : "were"} counted as asked again:
                  <ul className="mt-1 list-[circle] space-y-1 pl-5">
                    {merged.map((m) => (
                      <li key={`${m.id}-${m.submitted_text}`}>
                        &ldquo;{m.name}&rdquo; (now asked {m.times_reported}×)
                      </li>
                    ))}
                  </ul>
                </>
              )}
              {r.research_job_id && <ResearchStatus jobId={r.research_job_id} />}
              {r.research_note && (
                <span className="block text-muted-foreground">Web search not started: {r.research_note}</span>
              )}
            </li>
          );
        })}
        {result.company_questions_created.length + result.company_questions_merged.length > 0 && (
          <li>
            {result.company_questions_created.length} new question
            {result.company_questions_created.length === 1 ? "" : "s"} for all roles at {result.company.name}
            {result.company_questions_merged.length > 0 &&
              `, ${result.company_questions_merged.length} counted as asked again`}
            .
          </li>
        )}
        {createdBits.length > 0 && <li>Also added {createdBits.join(", ")}.</li>}
        {tips > 0 && (
          <li>
            {tips} Good to know {tips === 1 ? "entry" : "entries"} saved
            {result.tips_merged > 0 && `, ${result.tips_merged} of them already known and counted again`}.
          </li>
        )}
      </ul>
      <div className="flex flex-wrap gap-2">
        {next &&
          (searching ? (
            <>
              <Button size="sm" disabled>
                <Loader2 className="size-4 animate-spin" aria-hidden />
                Searching the web…
              </Button>
              <Link
                href={`/${next}/${roleHref}`}
                className="self-center text-sm text-muted-foreground underline underline-offset-2 hover:text-foreground"
              >
                Continue without waiting
              </Link>
            </>
          ) : (
            <Link href={`/${next}/${roleHref}`} className={buttonVariants({ size: "sm" })}>
              Continue to {next === "practice" ? "practice" : "the interview"}
            </Link>
          ))}
        {next !== "practice" && (
          <Link href={`/practice/${roleHref}`} className={buttonVariants({ size: "sm", variant: "outline" })}>
            Practice this role
          </Link>
        )}
        {next !== "interview" && (
          <Link href={`/interview/${roleHref}`} className={buttonVariants({ size: "sm", variant: "outline" })}>
            Interview for this role
          </Link>
        )}
        <Button size="sm" variant={next ? "outline" : "default"} onClick={onAddMore}>
          Add more questions
        </Button>
      </div>
    </div>
  );
}

// ---------- Step confirmation: "Did you mean …?" ----------

function StepConfirm({
  kind,
  typed,
  confirmed,
  pending,
  result,
  error,
  onCheck,
  onSame,
  onDifferent,
}: {
  kind: "company" | "role";
  typed: string;
  confirmed: boolean;
  pending: boolean;
  result: NameCheck | undefined;
  error: Error | null;
  onCheck: () => void;
  onSame: (match: NonNullable<NameCheck["match"]>) => void;
  onDifferent: () => void;
}) {
  if (confirmed) {
    return (
      <p className="text-sm text-green-700 dark:text-green-400">
        New {kind} &ldquo;{typed}&rdquo; confirmed.
      </p>
    );
  }
  const match = result?.match;
  if (match && !result.exact) {
    return (
      <div className="space-y-2 rounded border border-amber-500/50 bg-amber-500/5 p-3 text-sm">
        <p>
          Did you mean the existing {kind} <span className="font-medium">{match.existing_label}</span>?
        </p>
        <p className="text-muted-foreground">
          AI: {match.verdict.reason} ({Math.round(match.verdict.confidence * 100)}% sure)
        </p>
        <div className="flex flex-wrap gap-2">
          <Button type="button" size="sm" onClick={() => onSame(match)}>
            Yes, use {match.existing_label}
          </Button>
          <Button type="button" size="sm" variant="outline" onClick={onDifferent}>
            No, &ldquo;{typed}&rdquo; is different
          </Button>
        </div>
      </div>
    );
  }
  return (
    <div className="flex flex-wrap items-center gap-3">
      <Button type="button" variant="outline" disabled={!typed.trim() || pending} onClick={onCheck}>
        {pending ? "Checking…" : "Continue"}
      </Button>
      <span className="text-xs text-muted-foreground">
        We check whether this {kind} already exists under another name.
      </span>
      {error && <span className="text-sm text-destructive">Check failed. Please try again.</span>}
    </div>
  );
}

// ---------- Possible duplicates of one question ----------

function DuplicateReview({
  check,
  onDecide,
}: {
  check: QuestionCheck;
  onDecide: (decision: QuestionCheck["decision"]) => void;
}) {
  const decided = check.decision;
  if (decided) {
    const target =
      decided !== "different" ? check.matches.find((m) => m.id === decided.mergeInto) : undefined;
    return (
      <div className="flex flex-wrap items-center gap-2 rounded border p-3 text-sm">
        <span>
          {target
            ? <>Counted as the existing question &ldquo;{target.text}&rdquo; (asked again).</>
            : "Saved as a new question."}
        </span>
        <Button type="button" size="sm" variant="ghost" onClick={() => onDecide(null)}>
          Change
        </Button>
      </div>
    );
  }
  return (
    <div className="space-y-3 rounded border border-amber-500/50 bg-amber-500/5 p-3 text-sm">
      <p className="font-medium">Is this the same as an existing question?</p>
      {check.matches.map((m) => (
        <div key={m.id} className="space-y-2 rounded border bg-background p-3">
          <p>&ldquo;{m.text}&rdquo;</p>
          <p className="text-xs text-muted-foreground">
            AI: {m.verdict.same ? "probably the same" : "probably different"} (
            {Math.round(m.verdict.confidence * 100)}%). {m.verdict.reason}
          </p>
          <Button type="button" size="sm" onClick={() => onDecide({ mergeInto: m.id })}>
            Same question
          </Button>
        </div>
      ))}
      <Button type="button" size="sm" variant="outline" onClick={() => onDecide("different")}>
        Different question, save as new
      </Button>
    </div>
  );
}

function WebSearchOption({
  checked,
  onChange,
  setup,
}: {
  checked: boolean;
  onChange: (checked: boolean) => void;
  setup: boolean;
}) {
  return (
    <label className="flex items-start gap-2 rounded border border-dashed p-3 text-sm">
      <input
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="mt-0.5"
      />
      <span>
        <span className="font-medium">
          {setup
            ? "Search the internet for reported questions (recommended)"
            : "Also find questions on the internet"}
        </span>
        <span className="block text-muted-foreground">
          {setup
            ? "Takes about a minute after saving. Found questions are marked as unverified."
            : "Searches interview reports online after saving (about a minute). Found questions are marked as unverified and ranked below yours. You can save without writing any question yourself if this is ticked."}
        </span>
      </span>
    </label>
  );
}

/** "N questions available" for the chosen role, so nobody saves a role that would be empty. */
function AvailabilityPreview({
  params,
  webSearch,
}: {
  params: Parameters<typeof api.availability>[0];
  webSearch: boolean;
}) {
  const q = useQuery({
    queryKey: ["availability", params],
    queryFn: () => api.availability(params),
    staleTime: 60_000,
  });
  if (q.isLoading) return <p className="text-sm text-muted-foreground">Checking available questions…</p>;
  if (!q.data) return null;
  const { own, borrowable, sources } = q.data;
  const total = own + borrowable;
  return (
    <div
      className={`rounded-lg border p-3 text-sm ${
        total > 0 ? "border-emerald-600/30 bg-emerald-600/5" : "border-amber-500/50 bg-amber-500/5"
      }`}
    >
      {total > 0 ? (
        <p>
          <span className="font-medium">{total} question{total === 1 ? "" : "s"} available</span>
          {own > 0 && ` (${own} for this role`}
          {own > 0 && borrowable > 0 && `, ${borrowable} from the same job elsewhere`}
          {own > 0 && ")"}
          {own === 0 && borrowable > 0 && ` from ${sources.join(", ")}`}. Interviews and practice
          work right away.
        </p>
      ) : (
        <p>
          <span className="font-medium">No questions available yet</span> for this role.{" "}
          {webSearch
            ? "The internet search will look for some after saving."
            : "Add some below, or tick the internet search, so interviews have questions."}
        </p>
      )}
    </div>
  );
}
