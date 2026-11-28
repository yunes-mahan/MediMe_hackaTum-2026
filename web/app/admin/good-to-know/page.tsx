"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, LANGUAGES, TIP_KINDS, type AdminTip, type TipKind } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Choice, Field } from "@/components/contribute/fields";
import { DeleteButton, errorText, InlineEdit, Pill } from "@/components/admin/shared";
import { formatDate } from "@/lib/format";
import { useCan } from "@/lib/useCan";

const KIND_OPTIONS = Object.entries(TIP_KINDS).map(([value, label]) => ({ value, label }));

/** What colleagues shared about companies and roles that is not a question. */
export default function AdminGoodToKnowPage() {
  const [company, setCompany] = useState<string | null>(null);
  const [kind, setKind] = useState<TipKind | null>(null);
  const companies = useQuery({ queryKey: ["knowledge", "companies"], queryFn: api.adminCompanies });
  const tips = useQuery({
    queryKey: ["knowledge", "good-to-know", company, kind],
    queryFn: () => api.adminTips({ company: company ?? undefined, kind: kind ?? undefined }),
  });

  return (
    <div className="space-y-4">
      <p className="text-sm text-muted-foreground">
        Shown to everyone before practice and interviews, and given to the AI interviewer. Remove anything wrong or
        anything that names a person.
      </p>
      <div className="grid gap-3 sm:grid-cols-2 md:max-w-xl">
        <Field label="Company">
          {(id) => (
            <Choice
              id={id}
              value={company}
              onChange={setCompany}
              options={(companies.data ?? []).map((c) => ({ value: c.name, label: c.name }))}
              placeholder="All"
              emptyLabel="All"
            />
          )}
        </Field>
        <Field label="Kind">
          {(id) => (
            <Choice
              id={id}
              value={kind}
              onChange={(v) => setKind(v as TipKind | null)}
              options={KIND_OPTIONS}
              placeholder="All"
              emptyLabel="All"
            />
          )}
        </Field>
      </div>
      {tips.error && <p className="text-sm text-destructive">{errorText(tips.error)}</p>}
      {tips.isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
      {tips.data?.length === 0 && <p className="text-sm text-muted-foreground">No entries found.</p>}
      {!!tips.data?.length && (
        <ul className="divide-y rounded-lg border">
          {tips.data.map((t) => (
            <TipRow key={t.id} tip={t} />
          ))}
        </ul>
      )}
    </div>
  );
}

function TipRow({ tip: t }: { tip: AdminTip }) {
  const may = useCan();
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const refresh = () => void queryClient.invalidateQueries({ queryKey: ["knowledge"] });
  const save = useMutation({
    mutationFn: (changes: Record<string, string | null>) =>
      api.editTip(t.id, {
        ...(changes.text ? { text: changes.text } : {}),
        ...(changes.kind ? { kind: changes.kind as TipKind } : {}),
      }),
    onSuccess: () => {
      refresh();
      setEditing(false);
    },
  });
  const remove = useMutation({ mutationFn: () => api.deleteKnowledge("good-to-know", t.id), onSuccess: refresh });

  return (
    <li className="p-3 text-sm">
      <div className="flex flex-wrap items-start gap-3">
        <div className="min-w-0 flex-1">
          <p className="font-medium">{t.text}</p>
          <div className="mt-2 flex flex-wrap gap-1.5 text-muted-foreground">
            <Pill>{t.role_title ? `${t.company} · ${t.role_title}` : `${t.company} · whole company`}</Pill>
            <Pill>{TIP_KINDS[t.kind]}</Pill>
            {t.language && <Pill>{LANGUAGES[t.language]}</Pill>}
            <Pill>Reported {t.times_reported}×</Pill>
            {t.created_at && <Pill>Added {formatDate(t.created_at)}</Pill>}
          </div>
        </div>
        <div className="flex gap-2">
          {may("knowledge.edit", t.company) && (
            <Button size="sm" variant="outline" onClick={() => setEditing((e) => !e)}>
              {editing ? "Close" : "Edit"}
            </Button>
          )}
          {may("knowledge.delete", t.company) && (
            <DeleteButton
              pending={remove.isPending}
              confirmText="Delete this entry? It is no longer shown to anyone or given to the AI."
              onDelete={() => remove.mutate()}
            />
          )}
        </div>
      </div>
      {remove.error && <p className="mt-2 text-destructive">{errorText(remove.error)}</p>}
      {editing && (
        <InlineEdit
          fields={[
            { key: "text", label: "Text", value: t.text, maxLength: 300, required: true, multiline: true },
            { key: "kind", label: "Kind", value: t.kind, maxLength: 20, required: true, options: KIND_OPTIONS },
          ]}
          pending={save.isPending}
          error={save.error}
          onSave={(changes) => save.mutate(changes)}
          onCancel={() => setEditing(false)}
        />
      )}
    </li>
  );
}
