"use client";

import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type AdminInterviewer } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { DeleteButton, errorText, InlineEdit } from "@/components/admin/shared";
import { useCan } from "@/lib/useCan";

export default function AdminInterviewersPage() {
  return (
    <Suspense fallback={null}>
      <Interviewers />
    </Suspense>
  );
}

function Interviewers() {
  const interviewers = useQuery({ queryKey: ["knowledge", "interviewers"], queryFn: api.adminInterviewers });
  const [filter, setFilter] = useState(useSearchParams().get("q") ?? "");
  const shown = (interviewers.data ?? []).filter((i) =>
    `${i.name} ${i.company ?? ""}`.toLowerCase().includes(filter.trim().toLowerCase()),
  );

  return (
    <div className="space-y-4">
      <input
        aria-label="Filter interviewers by name or company"
        placeholder="Filter by name or company"
        value={filter}
        onChange={(e) => setFilter(e.target.value)}
        className="w-full max-w-sm rounded border bg-background px-3 py-2 text-sm"
      />
      {interviewers.error && <p className="text-sm text-destructive">{errorText(interviewers.error)}</p>}
      {interviewers.isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
      <ul className="divide-y rounded-lg border">
        {shown.map((i) => (
          <InterviewerRow key={i.id} interviewer={i} />
        ))}
      </ul>
    </div>
  );
}

function InterviewerRow({ interviewer: i }: { interviewer: AdminInterviewer }) {
  const may = useCan();
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const refresh = () => void queryClient.invalidateQueries({ queryKey: ["knowledge"] });
  const save = useMutation({
    mutationFn: (changes: Record<string, string | null>) => api.editInterviewer(i.id, changes),
    onSuccess: () => {
      refresh();
      setEditing(false);
    },
  });
  const remove = useMutation({ mutationFn: () => api.deleteKnowledge("interviewers", i.id), onSuccess: refresh });

  return (
    <li className="p-3 text-sm">
      <div className="flex flex-wrap items-center gap-3">
        <div className="min-w-0 flex-1">
          <span className="font-medium">{i.name}</span>
          {i.title && <span className="text-muted-foreground"> · {i.title}</span>}
          {i.company && <span className="text-muted-foreground"> · {i.company}</span>}
        </div>
        <span className="text-muted-foreground">
          asked {i.questions} question{i.questions === 1 ? "" : "s"}
        </span>
        {may("knowledge.edit", i.company) && (
          <Button size="sm" variant="outline" onClick={() => setEditing((e) => !e)}>
            {editing ? "Close" : "Edit"}
          </Button>
        )}
        {may("knowledge.delete", i.company) && (
          <DeleteButton
            pending={remove.isPending}
            confirmText={`Delete ${i.name}? Their ${i.questions} question(s) stay, only the link to this person is removed.`}
            onDelete={() => remove.mutate()}
          />
        )}
      </div>
      {remove.error && <p className="mt-2 text-destructive">{errorText(remove.error)}</p>}
      {editing && (
        <InlineEdit
          fields={[
            { key: "name", label: "Name", value: i.name, maxLength: 100, required: true },
            { key: "title", label: "Job title", value: i.title, maxLength: 200 },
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
