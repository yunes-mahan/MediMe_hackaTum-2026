"use client";

import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ImagePlus, Music, RefreshCw, ScanLine, Trash2 } from "lucide-react";
import { api, type CaseFull, type CaseMedia, type MediaKind } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { errorText } from "@/components/auth/auth-form";

export const MEDIA_KINDS: Record<MediaKind, { label: string; help: string; accept: string }> = {
  scan: { label: "Scan of a record", help: "A scanned letter, lab report or image, shown with an earlier record.", accept: "image/png,image/jpeg,image/webp" },
  finding_image: { label: "Examination image", help: "What the doctor sees on examination, e.g. the tongue or a rash.", accept: "image/png,image/jpeg,image/webp" },
  finding_sound: { label: "Examination sound", help: "What the doctor hears, e.g. the cough or the breathing.", accept: "audio/*" },
};

function sizeText(bytes: number): string {
  return bytes > 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.round(bytes / 1024)} KB`;
}

/** Admin: the files of a case. Add, replace, rename, delete. */
export function CaseMediaManager({ c }: { c: CaseFull }) {
  const media = useQuery({ queryKey: ["case-media", c.id], queryFn: () => api.caseMedia(c.id) });
  // Scans are managed with their record (Earlier records).
  const items = (media.data ?? []).filter((m) => m.kind !== "scan");
  return (
    <section>
      <h2 className="text-lg font-semibold">Examination images and sounds</h2>
      <p className="mt-1 text-sm text-muted-foreground">
        Shown in the call when the student asks for something that fits &ldquo;Shown when&rdquo;, and never for an
        inappropriate request. Scans belong to Earlier records above.
      </p>
      {media.error && <p className="mt-2 text-sm text-destructive">{errorText(media.error)}</p>}
      <ul className="mt-4 grid gap-3 sm:grid-cols-2">
        {items.map((m) => (
          <li key={m.id}>
            <MediaCard c={c} m={m} />
          </li>
        ))}
      </ul>
      {media.data && items.length === 0 && <p className="mt-2 text-sm text-muted-foreground">No files yet.</p>}
      <AddMedia c={c} />
    </section>
  );
}

function Preview({ m }: { m: CaseMedia }) {
  if (m.kind === "finding_sound") return <audio controls preload="none" src={m.url} className="w-full" />;
  // eslint-disable-next-line @next/next/no-img-element -- signed link to a local file
  return <img src={m.url} alt={m.title} className="h-40 w-full rounded-lg bg-muted object-contain" />;
}

function MediaCard({ c, m }: { c: CaseFull; m: CaseMedia }) {
  const queryClient = useQueryClient();
  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["case-media", c.id] });
    void queryClient.invalidateQueries({ queryKey: ["admin-case", c.id] });
  };
  const fileRef = useRef<HTMLInputElement>(null);
  const [title, setTitle] = useState(m.title);
  const [trigger, setTrigger] = useState(m.trigger ?? "");
  const finding = m.kind !== "scan";
  const changed = (title.trim() && title.trim() !== m.title) || (finding && trigger.trim() && trigger.trim() !== (m.trigger ?? ""));
  const save = useMutation({
    mutationFn: () => api.editCaseMedia(c.id, m.id, finding ? { title: title.trim(), trigger: trigger.trim() } : { title: title.trim() }),
    onSuccess: refresh,
  });
  const replace = useMutation({ mutationFn: (f: File) => api.replaceCaseMediaFile(c.id, m.id, f), onSuccess: refresh });
  const remove = useMutation({ mutationFn: () => api.deleteCaseMedia(c.id, m.id), onSuccess: refresh });
  const record = m.record_id ? c.records.find((r) => r.id === m.record_id) : null;
  const Icon = m.kind === "finding_sound" ? Music : m.kind === "scan" ? ScanLine : ImagePlus;
  const error = save.error ?? replace.error ?? remove.error;
  return (
    <div className="space-y-2 rounded-xl border bg-card p-3 text-sm">
      <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
        <Icon aria-hidden className="size-3.5" />
        {MEDIA_KINDS[m.kind].label}
        {record && ` · ${record.title}`} · {sizeText(m.size)} · {m.source === "seed" ? "from the seed" : "added by an admin"}
      </p>
      <Preview m={m} />
      <input
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        aria-label="Title"
        className="h-8 w-full rounded-lg border bg-background px-2"
      />
      {finding && (
        <label className="block text-xs text-muted-foreground">
          Shown when
          <input
            value={trigger}
            onChange={(e) => setTrigger(e.target.value)}
            className="mt-1 h-8 w-full rounded-lg border bg-background px-2 text-sm text-foreground"
          />
        </label>
      )}
      {changed && (
        <Button size="sm" onClick={() => save.mutate()} disabled={save.isPending}>
          Save changes
        </Button>
      )}
      <div className="flex flex-wrap gap-2">
        <input
          ref={fileRef}
          type="file"
          accept={MEDIA_KINDS[m.kind].accept}
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) replace.mutate(f);
            e.target.value = "";
          }}
        />
        <Button size="sm" variant="outline" onClick={() => fileRef.current?.click()} disabled={replace.isPending}>
          <RefreshCw aria-hidden className="size-3.5" />
          {replace.isPending ? "Uploading…" : "Replace file"}
        </Button>
        <Button
          size="sm"
          variant="destructive"
          onClick={() => window.confirm(`Delete "${m.title}"?`) && remove.mutate()}
          disabled={remove.isPending}
        >
          <Trash2 aria-hidden className="size-3.5" />
          Delete
        </Button>
      </div>
      {error && <p className="text-destructive">{errorText(error)}</p>}
    </div>
  );
}

function AddMedia({ c }: { c: CaseFull }) {
  const queryClient = useQueryClient();
  const [kind, setKind] = useState<Exclude<MediaKind, "scan">>("finding_image");
  const [title, setTitle] = useState("");
  const [trigger, setTrigger] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const add = useMutation({
    mutationFn: () =>
      api.addCaseMedia(c.id, file!, {
        kind,
        title: title.trim(),
        trigger: trigger.trim(),
      }),
    onSuccess: () => {
      setTitle("");
      setTrigger("");
      setFile(null);
      if (fileRef.current) fileRef.current.value = "";
      void queryClient.invalidateQueries({ queryKey: ["case-media", c.id] });
      void queryClient.invalidateQueries({ queryKey: ["admin-case", c.id] });
    },
  });
  const ready = file && title.trim() && trigger.trim();
  const select = "h-9 rounded-lg border bg-background px-2 text-sm";
  return (
    <div className="mt-4 space-y-3 rounded-xl border border-dashed p-4 text-sm">
      <p className="font-medium">Add a file</p>
      <div className="flex flex-wrap gap-3">
        <select value={kind} onChange={(e) => setKind(e.target.value as Exclude<MediaKind, "scan">)} className={select} aria-label="Kind">
          {(["finding_image", "finding_sound"] as const).map((k) => (
            <option key={k} value={k}>
              {MEDIA_KINDS[k].label}
            </option>
          ))}
        </select>
        <input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder={kind === "finding_sound" ? "e.g. Barking cough" : "e.g. Tongue"}
          className="h-9 min-w-48 flex-1 rounded-lg border bg-background px-2"
          aria-label="Title"
        />
      </div>
      <input
        value={trigger}
        onChange={(e) => setTrigger(e.target.value)}
        placeholder={kind === "finding_sound" ? "Shown when: the doctor asks to hear the cough" : "Shown when: the doctor asks to see the tongue"}
        className="h-9 w-full rounded-lg border bg-background px-2"
        aria-label="Shown when"
      />
      <p className="text-xs text-muted-foreground">
        {MEDIA_KINDS[kind].help}
        {" "}The patient shows it only when the student asks for something that fits, and never for an inappropriate request.
      </p>
      <div className="flex flex-wrap items-center gap-3">
        <input
          ref={fileRef}
          type="file"
          accept={MEDIA_KINDS[kind].accept}
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          className="text-sm"
        />
        <Button onClick={() => add.mutate()} disabled={!ready || add.isPending}>
          {add.isPending ? "Uploading…" : "Add"}
        </Button>
      </div>
      {add.error && <p className="text-destructive">{errorText(add.error)}</p>}
    </div>
  );
}
