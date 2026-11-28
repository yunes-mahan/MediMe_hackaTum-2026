"use client";

import { useEffect, useMemo, useState } from "react";
import { ChevronLeft, ExternalLink, Folder, FolderOpen, Inbox, Layers, Maximize2, Minimize2, X } from "lucide-react";
import type { CaseChart, ChartItem, RecordFile } from "@/lib/api";
import { ImageViewer, KIND } from "@/components/cases/patient-file";
import { cn } from "@/lib/utils";

/** Standard folders, like the tabs of a hospital record (EHR chart review). */
export const STANDARD_FOLDERS = [
  "Visits and notes",
  "Letters and referrals",
  "Lab results",
  "Imaging",
  "ECG and vitals",
  "Medication",
] as const;

const FOLDER_OF_KIND: Record<ChartItem["kind"], (typeof STANDARD_FOLDERS)[number]> = {
  note: "Visits and notes",
  history: "Visits and notes",
  letter: "Letters and referrals",
  lab: "Lab results",
  imaging: "Imaging",
  ecg: "ECG and vitals",
  vitals: "ECG and vitals",
  medication: "Medication",
};

export function folderOf(doc: { kind: ChartItem["kind"]; folder?: string | null }): string {
  return doc.folder?.trim() || FOLDER_OF_KIND[doc.kind];
}

type Doc = {
  key: string;
  kind: ChartItem["kind"];
  title: string;
  content: string;
  when: string;
  today: boolean;
  folder: string;
  /** The real documents: PDF report and images (older records: one scan). */
  files: RecordFile[];
};

const ALL = "__all";
const TODAY = "__today";

/**
 * The patient's file like a folder window on a PC: folders on the left,
 * documents in the middle, the open document on the right (stacked on phones).
 */
export function FileExplorer({
  c,
  onClose,
  className,
  dark = false,
  initialFolder,
}: {
  c: CaseChart;
  onClose?: () => void;
  className?: string;
  /** Inside the call (dark screen). */
  dark?: boolean;
  /** Folder to open first, if it has documents. */
  initialFolder?: string;
}) {
  const docs = useMemo<Doc[]>(
    () => [
      ...c.chart.map((d) => ({
        key: `today-${d.id}`, kind: d.kind, title: d.title, content: d.content, when: "Today", today: true,
        folder: folderOf(d), files: [],
      })),
      ...c.records.map((r) => ({
        key: `record-${r.id}`, kind: r.kind, title: r.title, content: r.content, when: r.when, today: false,
        folder: folderOf(r),
        files: r.files?.length
          ? r.files
          : r.scan_url
            ? [{ url: r.scan_url, title: r.title, content_type: "image/webp", credit: r.scan_credit ?? null }]
            : [],
      })),
    ],
    [c],
  );
  const folders = useMemo(() => {
    const used = new Set(docs.map((d) => d.folder));
    const custom = [...used].filter((f) => !(STANDARD_FOLDERS as readonly string[]).includes(f)).sort();
    return [...STANDARD_FOLDERS.filter((f) => used.has(f)), ...custom];
  }, [docs]);
  const [folder, setFolder] = useState<string>(() =>
    initialFolder && docs.some((d) => d.folder === initialFolder) ? initialFolder : ALL,
  );
  const [open, setOpen] = useState<Doc | null>(null);
  const [zoom, setZoom] = useState<RecordFile | null>(null);
  const [full, setFull] = useState(false);
  useEffect(() => {
    if (!full) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setFull(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [full]);
  const shown = docs.filter((d) => folder === ALL || (folder === TODAY ? d.today : d.folder === folder));
  const label = folder === ALL ? "All documents" : folder === TODAY ? "For today's visit" : folder;

  const pane = dark ? "bg-slate-900 text-white" : "bg-card";
  const muted = dark ? "text-white/60" : "text-muted-foreground";
  const line = dark ? "border-white/10" : "border-border";
  const active = dark ? "bg-white/15 text-white" : "bg-teal-soft text-primary";
  const hover = dark ? "hover:bg-white/10" : "hover:bg-muted";

  const nav = (key: string, text: string, count: number, Icon: typeof Folder) => (
    <button
      key={key}
      type="button"
      onClick={() => {
        setFolder(key);
        setOpen(null);
      }}
      className={cn("flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-sm", folder === key ? active : hover)}
    >
      <Icon aria-hidden className="size-4 shrink-0" />
      <span className="min-w-0 flex-1 truncate">{text}</span>
      <span className={cn("text-xs", muted)}>{count}</span>
    </button>
  );

  return (
    <>
    {full && <div aria-hidden className="fixed inset-0 z-40 bg-black/60" onClick={() => setFull(false)} />}
    <div
      className={cn(
        "flex flex-col overflow-hidden rounded-2xl border shadow-lg",
        line,
        pane,
        full ? "fixed inset-3 z-50 sm:inset-6" : className,
      )}
      lang={c.language}
    >
      <div className={cn("flex items-center gap-3 border-b px-3 py-2", line, dark ? "bg-slate-800" : "bg-muted/60")}>
        <span aria-hidden className="flex gap-1.5">
          <span className="size-3 rounded-full bg-[#ff5f57]" />
          <span className="size-3 rounded-full bg-[#febc2e]" />
          <span className="size-3 rounded-full bg-[#28c840]" />
        </span>
        <p className="min-w-0 flex-1 truncate text-sm font-medium">Patient file · {c.patient_name}</p>
        <button
          type="button"
          onClick={() => setFull((v) => !v)}
          aria-label={full ? "Leave full screen" : "Full screen"}
          title={full ? "Leave full screen" : "Full screen"}
          className={cn("rounded p-1", hover)}
        >
          {full ? <Minimize2 className="size-4" /> : <Maximize2 className="size-4" />}
        </button>
        {onClose && (
          <button type="button" onClick={onClose} aria-label="Close the patient file" className={cn("rounded p-1", hover)}>
            <X className="size-4" />
          </button>
        )}
      </div>
      <div className="grid min-h-0 flex-1 md:grid-cols-[13rem_17rem_1fr]">
        <nav aria-label="Folders" className={cn("space-y-0.5 border-b p-2 md:border-b-0 md:border-r", line, open && "hidden md:block")}>
          {nav(ALL, "All documents", docs.length, Layers)}
          {nav(TODAY, "For today's visit", docs.filter((d) => d.today).length, Inbox)}
          <p className={cn("px-2 pb-1 pt-3 text-[11px] font-semibold uppercase tracking-wide", muted)}>Folders</p>
          {folders.map((f) => nav(f, f, docs.filter((d) => d.folder === f).length, folder === f ? FolderOpen : Folder))}
        </nav>
        <ul
          aria-label={label}
          className={cn("min-h-0 overflow-y-auto border-b p-2 md:border-b-0 md:border-r", line, open && "hidden md:block")}
        >
          {shown.length === 0 && <li className={cn("p-3 text-sm", muted)}>This folder is empty.</li>}
          {shown.map((d) => {
            const k = KIND[d.kind];
            const Icon = k.icon;
            return (
              <li key={d.key}>
                <button
                  type="button"
                  onClick={() => setOpen(d)}
                  className={cn("flex w-full items-start gap-2.5 rounded-lg p-2 text-left", open?.key === d.key ? active : hover)}
                >
                  <span className={cn("mt-0.5 grid size-8 shrink-0 place-items-center rounded-lg", dark ? "bg-white/10" : k.tone)}>
                    <Icon aria-hidden className="size-4" />
                  </span>
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-medium">{d.title}</span>
                    <span className={cn("block text-xs", muted)}>
                      {d.when} · {k.label}
                      {fileSummary(d.files)}
                    </span>
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
        <section className={cn("min-h-0 overflow-y-auto p-4", !open && "hidden md:block")}>
          {open ? (
            <article>
              <button type="button" onClick={() => setOpen(null)} className={cn("mb-2 flex items-center gap-1 text-sm md:hidden", muted)}>
                <ChevronLeft className="size-4" /> Back
              </button>
              <p className={cn("text-[11px] font-semibold uppercase tracking-wide", muted)}>
                {KIND[open.kind].label} · {open.when} · {open.folder}
              </p>
              <h3 className="mt-1 text-lg font-semibold">{open.title}</h3>
              <Documents files={open.files} title={open.title} muted={muted} onZoom={setZoom} />
              {open.files.length > 0 ? (
                <details className="mt-4">
                  <summary className={cn("cursor-pointer text-sm font-medium", muted)}>Text of the document</summary>
                  <DocText content={open.content} />
                </details>
              ) : (
                <DocText content={open.content} />
              )}
            </article>
          ) : (
            <p className={cn("grid h-full place-items-center text-sm", muted)}>Choose a document to read it.</p>
          )}
        </section>
      </div>
      {zoom && <ImageViewer url={zoom.url} title={zoom.title} onClose={() => setZoom(null)} />}
    </div>
    </>
  );
}

function fileSummary(files: RecordFile[]): string {
  const pdfs = files.filter((f) => f.content_type === "application/pdf").length;
  const images = files.length - pdfs;
  return [pdfs ? " · PDF" : "", images ? ` · ${images} image${images > 1 ? "s" : ""}` : ""].join("");
}

/** The real documents first: images (click to enlarge) and the PDF report with all its pages. */
function Documents({
  files,
  title,
  muted,
  onZoom,
}: {
  files: RecordFile[];
  title: string;
  muted: string;
  onZoom: (f: RecordFile) => void;
}) {
  const images = files.filter((f) => f.content_type !== "application/pdf");
  const pdfs = files.filter((f) => f.content_type === "application/pdf");
  if (files.length === 0) return null;
  return (
    <div className="mt-3 space-y-4">
      {images.length > 0 && (
        <ul className={cn("grid gap-3", images.length > 1 && "sm:grid-cols-2")}>
          {images.map((f) => (
            <li key={f.url}>
              <button type="button" onClick={() => onZoom(f)} className="block w-full overflow-hidden rounded-lg border bg-black">
                {/* eslint-disable-next-line @next/next/no-img-element -- signed link to a local file */}
                <img src={f.url} alt={f.title} className="max-h-[55vh] w-full object-contain" />
                <span className="block bg-black/70 px-2 py-1 text-left text-xs text-white">{f.title} · click to enlarge</span>
              </button>
              {f.credit && <p className={cn("mt-1 break-all text-[11px]", muted)}>{f.credit}</p>}
            </li>
          ))}
        </ul>
      )}
      {pdfs.map((f) => (
        <div key={f.url}>
          <iframe src={f.url} title={`${title} (PDF)`} className="h-[75vh] w-full rounded-lg border bg-white" />
          <a
            href={f.url}
            target="_blank"
            rel="noreferrer"
            className={cn("mt-1 inline-flex items-center gap-1 text-xs underline underline-offset-2", muted)}
          >
            <ExternalLink aria-hidden className="size-3" /> Open the PDF in a new tab
          </a>
        </div>
      ))}
    </div>
  );
}

function DocText({ content }: { content: string }) {
  // Laid-out report with tables (imported records): keep the columns.
  return /^-{6,}\s*$/m.test(content) ? (
    <pre className="mt-3 whitespace-pre-wrap break-words font-mono text-[11px] leading-relaxed">{content}</pre>
  ) : (
    <p className="mt-3 whitespace-pre-line text-sm leading-relaxed">{content}</p>
  );
}
