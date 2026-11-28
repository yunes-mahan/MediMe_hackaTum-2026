"use client";

import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CircleCheck, KeyRound, TriangleAlert } from "lucide-react";
import { api } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { Button } from "@/components/ui/button";
import { errorText } from "@/components/auth/auth-form";

/** Admin: the OpenAI API key for calls, feedback and adding patients. */
export default function AiKeyPage() {
  const queryClient = useQueryClient();
  const status = useQuery({ queryKey: ["ai-key"], queryFn: api.aiKeyStatus });
  const [key, setKey] = useState("");
  const done = (data: Awaited<ReturnType<typeof api.aiKeyStatus>>) => {
    queryClient.setQueryData(["ai-key"], data);
    setKey("");
  };
  const save = useMutation({ mutationFn: () => api.setAiKey(key.trim()), onSuccess: done });
  const test = useMutation({ mutationFn: api.testAiKey });
  const remove = useMutation({ mutationFn: api.removeAiKey, onSuccess: done });
  const s = status.data;

  const submit = (e: FormEvent) => {
    e.preventDefault();
    test.reset();
    save.mutate();
  };

  return (
    <div className="max-w-2xl space-y-6">
      <p className="text-sm text-muted-foreground">
        The OpenAI API key runs the patient calls, the feedback and adding patients. It is stored encrypted on this
        server, never shown again in full and never sent to the browser.
      </p>
      {status.error && <p className="text-sm text-destructive">{errorText(status.error)}</p>}
      {s && (
        <section
          className={`flex items-start gap-3 rounded-2xl border p-4 text-sm ${
            s.source ? "border-success/40 bg-success-soft" : "border-warning/40 bg-warning-soft"
          }`}
        >
          {s.source ? (
            <CircleCheck aria-hidden className="mt-0.5 size-5 shrink-0 text-success" />
          ) : (
            <TriangleAlert aria-hidden className="mt-0.5 size-5 shrink-0 text-warning" />
          )}
          <div className="space-y-1">
            {s.source === "manage" && (
              <p>
                Key <span className="font-mono">{s.hint}</span> set here
                {s.set_by && ` by ${s.set_by}`}
                {s.set_at && `, ${formatDateTime(s.set_at)}`}.
              </p>
            )}
            {s.source === "env" && (
              <p>
                Key <span className="font-mono">{s.hint}</span> from <span className="font-mono">api/.env</span>. A key
                saved here replaces it.
              </p>
            )}
            {!s.source && <p>No key yet: calls, feedback and adding patients do not work until one is added.</p>}
            {s.source && (
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <Button size="sm" variant="outline" onClick={() => test.mutate()} disabled={test.isPending}>
                  {test.isPending ? "Testing…" : "Test the key"}
                </Button>
                {s.source === "manage" && (
                  <Button
                    size="sm"
                    variant="destructive"
                    disabled={remove.isPending}
                    onClick={() => window.confirm("Remove the key saved here?") && remove.mutate()}
                  >
                    Remove
                  </Button>
                )}
                {test.data && (
                  <span className={test.data.ok ? "text-success" : "text-destructive"}>{test.data.message}</span>
                )}
              </div>
            )}
          </div>
        </section>
      )}

      <form onSubmit={submit} className="space-y-3 rounded-2xl border bg-card p-5">
        <h2 className="flex items-center gap-2 font-semibold">
          <KeyRound aria-hidden className="size-5 text-primary" />
          {s?.source ? "Replace the key" : "Add the key"}
        </h2>
        <label className="block text-sm">
          <span className="font-medium">OpenAI API key</span>
          <input
            type="password"
            value={key}
            onChange={(e) => setKey(e.target.value)}
            autoComplete="off"
            spellCheck={false}
            placeholder="sk-…"
            className="mt-1 w-full rounded-lg border bg-background px-2 py-1.5 font-mono text-sm"
          />
        </label>
        <p className="text-xs text-muted-foreground">
          Create one at platform.openai.com under API keys. It is tested with OpenAI before it is saved.
        </p>
        <Button type="submit" disabled={key.trim().length < 20 || save.isPending}>
          {save.isPending ? "Testing and saving…" : "Save the key"}
        </Button>
        {save.error && <p className="text-sm text-destructive">{errorText(save.error)}</p>}
        {save.isSuccess && <p className="text-sm text-success">Saved. It is used from the next request on.</p>}
      </form>
    </div>
  );
}
