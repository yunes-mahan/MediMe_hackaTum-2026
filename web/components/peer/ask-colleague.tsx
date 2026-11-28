"use client";

import { useEffect, useId, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError, type Person } from "@/lib/api";
import { Button } from "@/components/ui/button";

/** Type a name, pick a colleague from the suggestions, and ask them for feedback. */
export function AskColleague({ sessionId }: { sessionId: string }) {
  const queryClient = useQueryClient();
  const inputId = useId();
  const listId = useId();
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const [asked, setAsked] = useState<string | null>(null);

  // Ask the API only once typing pauses.
  useEffect(() => {
    const timer = setTimeout(() => setQuery(text.trim()), 250);
    return () => clearTimeout(timer);
  }, [text]);

  const people = useQuery({
    queryKey: ["people", query],
    queryFn: () => api.searchPeople(query),
    enabled: query.length >= 2,
    staleTime: 60_000,
  });
  const ask = useMutation({
    mutationFn: (person: Person) => api.askColleague(sessionId, person.id),
    onSuccess: (_, person) => {
      setAsked(person.name ?? person.email);
      setText("");
      void queryClient.invalidateQueries({ queryKey: ["peer-requests", sessionId] });
    },
  });

  const error = ask.error
    ? ask.error instanceof ApiError && typeof (ask.error.body as { detail?: unknown })?.detail === "string"
      ? (ask.error.body as { detail: string }).detail
      : (ask.error as Error).message
    : null;

  return (
    <div className="space-y-2 rounded-lg border bg-card p-4 text-sm">
      <label htmlFor={inputId} className="font-medium">
        Ask a colleague for feedback
      </label>
      <p className="text-xs text-muted-foreground">
        They see this interview only: the report, the transcript and the recording if you saved it. You can withdraw the
        request at any time.
      </p>
      <input
        id={inputId}
        value={text}
        onChange={(e) => {
          setText(e.target.value);
          setAsked(null);
          ask.reset();
        }}
        placeholder="Type a name or email"
        autoComplete="off"
        aria-controls={listId}
        className="w-full rounded border bg-background px-3 py-2"
      />
      {query.length >= 2 && text.trim().length >= 2 && (
        <ul id={listId} aria-label="Suggestions" className="divide-y rounded border">
          {people.isLoading && <li className="p-2 text-muted-foreground">Searching…</li>}
          {people.data?.length === 0 && <li className="p-2 text-muted-foreground">No colleague found with that name.</li>}
          {people.data?.map((p) => (
            <li key={p.id} className="flex items-center justify-between gap-3 p-2">
              <span className="min-w-0 truncate">
                {p.name ?? p.email}
                {p.name && p.email && <span className="text-muted-foreground"> · {p.email}</span>}
              </span>
              <Button size="sm" variant="outline" disabled={ask.isPending} onClick={() => ask.mutate(p)}>
                Ask
              </Button>
            </li>
          ))}
        </ul>
      )}
      {asked && <p role="status">{asked} has been asked and will get a notification.</p>}
      {error && <p className="text-destructive">{error}</p>}
    </div>
  );
}
