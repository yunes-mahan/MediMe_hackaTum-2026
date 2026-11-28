"use client";

import { Suspense, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, LANGUAGES, QUESTION_TYPES, type AdminQuestion, type Language, type QuestionType } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Choice, Field, TextArea, TextInput } from "@/components/contribute/fields";
import { BORROW_LABEL, errorText, Pill, SOURCE_LABEL } from "@/components/admin/shared";
import { useCan } from "@/lib/useCan";

export default function AdminQuestionsPage() {
  return (
    <Suspense fallback={null}>
      <Questions />
    </Suspense>
  );
}

const TYPE_OPTIONS = Object.entries(QUESTION_TYPES).map(([value, label]) => ({ value, label }));
const SOURCE_OPTIONS = Object.entries(SOURCE_LABEL).map(([value, label]) => ({ value, label }));
const YES_NO = [
  { value: "true", label: "Yes" },
  { value: "false", label: "No" },
];

function Questions() {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  // Filters live in the address, so a filtered view can be bookmarked or linked.
  const get = (k: string) => params.get(k) ?? undefined;
  const filters = {
    industry: get("industry"),
    company: get("company"),
    role_id: get("role_id"),
    type: get("type"),
    source: get("source"),
    has_image: get("has_image") === undefined ? undefined : get("has_image") === "true",
    has_code: get("has_code") === undefined ? undefined : get("has_code") === "true",
    search: get("search"),
    page: Number(get("page") ?? 1),
  };
  const setFilter = (key: string, value: string | null) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "page") next.delete("page");
    router.replace(`${pathname}?${next}`);
  };

  const questions = useQuery({ queryKey: ["knowledge", "questions", filters], queryFn: () => api.adminQuestions(filters) });
  const companies = useQuery({ queryKey: ["knowledge", "companies"], queryFn: api.adminCompanies });
  const roles = useQuery({ queryKey: ["knowledge", "roles"], queryFn: api.adminRoles });
  const industries = [...new Set((companies.data ?? []).map((c) => c.industry).filter(Boolean))] as string[];
  const [search, setSearch] = useState(filters.search ?? "");

  const total = questions.data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / (questions.data?.page_size ?? 50)));

  return (
    <div className="space-y-4">
      <form
        className="flex flex-wrap items-end gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          setFilter("search", search.trim() || null);
        }}
      >
        <div className="min-w-56 flex-1">
          <Field label="Search in questions and follow-ups">
            {(id, invalid) => <TextInput id={id} invalid={invalid} value={search} onChange={setSearch} maxLength={200} />}
          </Field>
        </div>
        <Button type="submit" variant="outline">
          Search
        </Button>
      </form>
      <div className="grid gap-3 sm:grid-cols-4">
        <Filter label="Industry" value={filters.industry} options={industries.map((i) => ({ value: i, label: i }))} onChange={(v) => setFilter("industry", v)} />
        <Filter label="Company" value={filters.company} options={(companies.data ?? []).map((c) => ({ value: c.name, label: c.name }))} onChange={(v) => setFilter("company", v)} />
        <Filter
          label="Role"
          value={filters.role_id}
          options={(roles.data ?? [])
            .filter((r) => !filters.company || r.company === filters.company)
            .map((r) => ({ value: r.id, label: `${r.title} (${r.company})` }))}
          onChange={(v) => setFilter("role_id", v)}
        />
        <Filter label="Type" value={filters.type} options={TYPE_OPTIONS} onChange={(v) => setFilter("type", v)} />
        <Filter label="Source" value={filters.source} options={SOURCE_OPTIONS} onChange={(v) => setFilter("source", v)} />
        <Filter label="Has image" value={get("has_image")} options={YES_NO} onChange={(v) => setFilter("has_image", v)} />
        <Filter label="Has code" value={get("has_code")} options={YES_NO} onChange={(v) => setFilter("has_code", v)} />
      </div>

      {questions.error && <p className="text-sm text-destructive">{errorText(questions.error)}</p>}
      <p className="text-sm text-muted-foreground">
        {questions.isLoading ? "Loading…" : `${total} question${total === 1 ? "" : "s"} found`}
      </p>
      <ul className="divide-y rounded-lg border">
        {questions.data?.items.map((q) => (
          <QuestionRow key={q.id} q={q} />
        ))}
      </ul>
      {pages > 1 && (
        <div className="flex items-center gap-3 text-sm">
          <Button size="sm" variant="outline" disabled={filters.page <= 1} onClick={() => setFilter("page", String(filters.page - 1))}>
            Previous
          </Button>
          <span>
            Page {filters.page} of {pages}
          </span>
          <Button size="sm" variant="outline" disabled={filters.page >= pages} onClick={() => setFilter("page", String(filters.page + 1))}>
            Next
          </Button>
        </div>
      )}
    </div>
  );
}

function Filter({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: string | undefined;
  options: { value: string; label: string }[];
  onChange: (v: string | null) => void;
}) {
  return (
    <Field label={label}>
      {(id) => <Choice id={id} value={value ?? null} onChange={onChange} options={options} placeholder="All" emptyLabel="All" />}
    </Field>
  );
}

function QuestionRow({ q }: { q: AdminQuestion }) {
  const may = useCan();
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const remove = useMutation({
    mutationFn: () => api.deleteKnowledge("questions", q.id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["knowledge"] }),
  });

  return (
    <li className="p-3 text-sm">
      <div className="flex flex-wrap items-start gap-3">
        <div className="min-w-0 flex-1">
          <p className="font-medium">{q.text}</p>
          {q.follow_ups.length > 0 && (
            <ol className="mt-1 list-inside list-decimal text-muted-foreground">
              {q.follow_ups.map((f, i) => (
                <li key={i}>{f}</li>
              ))}
            </ol>
          )}
          <div className="mt-2 flex flex-wrap gap-1.5 text-muted-foreground">
            <Pill>
              {q.company} · {q.role_title ?? "All roles"}
            </Pill>
            {q.type && <Pill>{QUESTION_TYPES[q.type as QuestionType]}</Pill>}
            <Pill>{SOURCE_LABEL[q.source]}</Pill>
            {q.borrow_scope && <Pill>{BORROW_LABEL[q.borrow_scope]}</Pill>}
            {q.language && <Pill>{LANGUAGES[q.language]}</Pill>}
            {q.has_image && <Pill>Image</Pill>}
            {q.has_code && <Pill>Code</Pill>}
            <Pill>Reported {q.reports}×</Pill>
          </div>
        </div>
        <div className="flex gap-2">
          {may("knowledge.edit", q.company) && (
            <Button size="sm" variant="outline" onClick={() => setEditing((e) => !e)}>
              {editing ? "Close" : "Edit"}
            </Button>
          )}
          {may("knowledge.delete", q.company) && (
            <Button
              size="sm"
              variant="destructive"
              disabled={remove.isPending}
              onClick={() => window.confirm(`Delete this question and its ${q.reports} report(s)? This cannot be undone.`) && remove.mutate()}
            >
              Delete
            </Button>
          )}
        </div>
      </div>
      {remove.error && <p className="mt-2 text-destructive">{errorText(remove.error)}</p>}
      {editing && (
        <>
          <EditQuestion q={q} onDone={() => setEditing(false)} />
          <RegroupQuestion q={q} onDone={() => setEditing(false)} />
        </>
      )}
    </li>
  );
}

function EditQuestion({ q, onDone }: { q: AdminQuestion; onDone: () => void }) {
  const queryClient = useQueryClient();
  const [text, setText] = useState(q.text);
  const [type, setType] = useState<string | null>(q.type);
  const [difficulty, setDifficulty] = useState<string | null>(q.difficulty ? String(q.difficulty) : null);
  const [scope, setScope] = useState<string | null>(q.borrow_scope);
  const [language, setLanguage] = useState<string | null>(q.language);
  const [followUps, setFollowUps] = useState(q.follow_ups.join("\n"));
  const save = useMutation({
    mutationFn: () =>
      api.editQuestion(q.id, {
        text: text.trim(),
        ...(type ? { type: type as QuestionType } : {}),
        ...(difficulty ? { difficulty: Number(difficulty) } : {}),
        ...(scope ? { borrow_scope: scope as AdminQuestion["borrow_scope"] } : {}),
        ...(language ? { language: language as Language } : {}),
        follow_ups: followUps.split("\n").map((f) => f.trim()).filter(Boolean),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["knowledge"] });
      onDone();
    },
  });

  return (
    <div className="mt-3 space-y-3 rounded border bg-muted/30 p-3">
      <Field label="Question">
        {(id, invalid) => <TextArea id={id} invalid={invalid} value={text} onChange={setText} maxLength={1000} />}
      </Field>
      <div className="grid gap-3 sm:grid-cols-4">
        <Field label="Type">
          {(id) => <Choice id={id} value={type} onChange={setType} options={TYPE_OPTIONS} placeholder="Type" />}
        </Field>
        <Field label="Difficulty">
          {(id) => (
            <Choice
              id={id}
              value={difficulty}
              onChange={setDifficulty}
              options={["1", "2", "3", "4", "5"].map((d) => ({ value: d, label: d }))}
              placeholder="Not specified"
            />
          )}
        </Field>
        <Field label="Other companies may use it">
          {(id) => (
            <Choice
              id={id}
              value={scope}
              onChange={setScope}
              options={Object.entries(BORROW_LABEL).map(([value, label]) => ({ value, label }))}
              placeholder="Not labelled"
            />
          )}
        </Field>
        <Field label="Written in">
          {(id) => (
            <Choice
              id={id}
              value={language}
              onChange={setLanguage}
              options={Object.entries(LANGUAGES).map(([value, label]) => ({ value, label }))}
              placeholder="Not known"
            />
          )}
        </Field>
      </div>
      <Field label="Follow-up questions" hint="One per line, in the order they are asked (max 5).">
        {(id, invalid) => <TextArea id={id} invalid={invalid} value={followUps} onChange={setFollowUps} />}
      </Field>
      <div className="flex flex-wrap items-center gap-3">
        <Button size="sm" disabled={save.isPending || text.trim().length < 10} onClick={() => save.mutate()}>
          {save.isPending ? "Saving…" : "Save"}
        </Button>
        <Button size="sm" variant="ghost" onClick={onDone}>
          Cancel
        </Button>
        {save.error && <span className="text-destructive">{errorText(save.error)}</span>}
      </div>
    </div>
  );
}

/** Fix how a question is grouped: follow-up of another one, or asked in all roles of the company. */
function RegroupQuestion({ q, onDone }: { q: AdminQuestion; onDone: () => void }) {
  const queryClient = useQueryClient();
  const [mainId, setMainId] = useState<string | null>(null);
  // Candidates: the same role's questions and the company's questions for all roles.
  const candidates = useQuery({
    queryKey: ["knowledge", "regroup", q.company],
    queryFn: () => api.adminQuestions({ company: q.company }),
  });
  const options = (candidates.data?.items ?? [])
    .filter((c) => c.id !== q.id && (c.role_id === q.role_id || c.role_id === null))
    .map((c) => ({ value: c.id, label: c.role_id ? c.text : `${c.text} (all roles)` }));
  const done = () => {
    void queryClient.invalidateQueries({ queryKey: ["knowledge"] });
    onDone();
  };
  const followUp = useMutation({ mutationFn: () => api.makeFollowUp(q.id, mainId!), onSuccess: done });
  const allRoles = useMutation({ mutationFn: () => api.useForAllRoles(q.id), onSuccess: done });
  const error = followUp.error ?? allRoles.error;

  return (
    <div className="mt-3 space-y-3 rounded border bg-muted/30 p-3">
      <p className="font-medium">Grouping</p>
      <div className="flex flex-wrap items-end gap-3">
        <div className="min-w-64 flex-1">
          <Field label="Ask it as a follow-up of" hint="It is then only asked after that question. Old interviews keep it as it was.">
            {(id) => (
              <Choice
                id={id}
                value={mainId}
                onChange={setMainId}
                options={options}
                placeholder={candidates.isLoading ? "Loading…" : "Pick a question"}
              />
            )}
          </Field>
        </div>
        <Button size="sm" disabled={!mainId || followUp.isPending} onClick={() => followUp.mutate()}>
          {followUp.isPending ? "Saving…" : "Make follow-up"}
        </Button>
      </div>
      {q.role_id && (
        <div className="flex flex-wrap items-center gap-3">
          <Button size="sm" variant="outline" disabled={allRoles.isPending} onClick={() => allRoles.mutate()}>
            Use for all roles at {q.company}
          </Button>
          <span className="text-xs text-muted-foreground">
            For questions asked in every interview there, e.g. &ldquo;How long have you been at Reply?&rdquo;.
          </span>
        </div>
      )}
      {error && <p className="text-destructive">{errorText(error)}</p>}
    </div>
  );
}
