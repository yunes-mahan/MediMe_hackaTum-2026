"use client";

import { useEffect, useState } from "react";
import {
  Activity,
  CalendarClock,
  ClipboardList,
  Eye,
  EyeOff,
  FileText,
  FlaskConical,
  HeartPulse,
  History,
  Lightbulb,
  Mail,
  Pill,
  ScanLine,
  StickyNote,
  X,
  type LucideIcon,
} from "lucide-react";
import type { CaseChart, ChartItem } from "@/lib/api";
import { Button } from "@/components/ui/button";

export const KIND: Record<ChartItem["kind"], { label: string; icon: LucideIcon; tone: string }> = {
  note: { label: "Note", icon: StickyNote, tone: "bg-muted text-muted-foreground" },
  history: { label: "History", icon: ClipboardList, tone: "bg-teal-soft text-primary" },
  medication: { label: "Medication", icon: Pill, tone: "bg-success-soft text-success" },
  lab: { label: "Lab", icon: FlaskConical, tone: "bg-warning-soft text-warning" },
  ecg: { label: "ECG", icon: HeartPulse, tone: "bg-coral-soft text-coral" },
  imaging: { label: "Imaging", icon: ScanLine, tone: "bg-teal-soft text-primary" },
  letter: { label: "Letter", icon: Mail, tone: "bg-muted text-muted-foreground" },
  vitals: { label: "Vitals", icon: Activity, tone: "bg-coral-soft text-coral" },
};

/** What reception wrote down when the appointment was made. */
export function AppointmentSlip({ c }: { c: CaseChart }) {
  const returning = c.visit.type === "returning";
  return (
    <section className="rounded-2xl border bg-card p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 font-semibold">
          <CalendarClock aria-hidden className="size-5 text-primary" />
          Appointment
        </h2>
        <span
          className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
            returning ? "bg-teal-soft text-primary" : "bg-coral-soft text-coral"
          }`}
        >
          {returning ? "Returning patient" : "New patient"}
        </span>
      </div>
      <dl className="mt-3 grid gap-x-6 gap-y-1.5 text-sm sm:grid-cols-[max-content_1fr]">
        <dt className="text-muted-foreground">Patient</dt>
        <dd>
          {c.patient_name}, {c.patient_age}
          {c.occupation && `, ${c.occupation}`}
        </dd>
        {c.visit.booked_as && (
          <>
            <dt className="text-muted-foreground">Booked as</dt>
            <dd>{c.visit.booked_as}</dd>
          </>
        )}
        {c.visit.reason && (
          <>
            <dt className="text-muted-foreground">Reason given</dt>
            <dd lang={c.language} className="italic">&ldquo;{c.visit.reason}&rdquo;</dd>
          </>
        )}
        <dt className="text-muted-foreground">Time</dt>
        <dd>{c.time_limit_minutes} minutes</dd>
      </dl>
    </section>
  );
}

const HINT_KEY = "pp-show-hint";

/** Whether the student wants the one-line hint; remembered in this browser. */
export function useShowHint(): [boolean, (v: boolean) => void] {
  const [show, setShow] = useState(true);
  useEffect(() => {
    try {
      // Read after mount only: localStorage does not exist on the server.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setShow(window.localStorage.getItem(HINT_KEY) !== "0");
    } catch {
      // Storage blocked: the hint stays shown.
    }
  }, []);
  const set = (v: boolean) => {
    setShow(v);
    try {
      window.localStorage.setItem(HINT_KEY, v ? "1" : "0");
    } catch {
      // Storage blocked: applies until the page is closed.
    }
  };
  return [show, set];
}

/** The one-line hint, or a button to show it. Turned off, the student works it out like a real doctor. */
export function HintLine({ c }: { c: CaseChart }) {
  const [show, setShow] = useShowHint();
  if (!c.hint) return null;
  return (
    <div className="flex flex-wrap items-start justify-between gap-2 rounded-2xl border-l-4 border-primary bg-teal-soft/60 px-4 py-3">
      {show ? (
        <p lang={c.language} className="flex min-w-0 flex-1 items-start gap-2 text-sm">
          <Lightbulb aria-hidden className="mt-0.5 size-4 shrink-0 text-primary" />
          {c.hint}
        </p>
      ) : (
        <p className="text-sm text-muted-foreground">Hint hidden: work out what the patient needs, like in a real clinic.</p>
      )}
      <Button variant="ghost" size="sm" className="h-7 px-2" onClick={() => setShow(!show)}>
        {show ? <EyeOff aria-hidden className="size-3.5" /> : <Eye aria-hidden className="size-3.5" />}
        {show ? "Hide hint" : "Show hint"}
      </Button>
    </div>
  );
}

function DocumentItem({
  kind,
  title,
  content,
  when,
  scanUrl,
  onScan,
}: {
  kind: ChartItem["kind"];
  title: string;
  content: string;
  when?: string;
  scanUrl?: string | null;
  onScan?: () => void;
}) {
  const k = KIND[kind];
  const Icon = k.icon;
  return (
    <li className="flex gap-4 rounded-2xl border bg-card p-4">
      <span className={`grid size-10 shrink-0 place-items-center rounded-xl ${k.tone}`}>
        <Icon aria-hidden className="size-5" />
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
          {k.label}
          {when && <span className="font-normal normal-case tracking-normal"> · {when}</span>}
        </p>
        <p className="font-medium">{title}</p>
        <p className="mt-1.5 whitespace-pre-line text-sm leading-relaxed">{content}</p>
      </div>
      {scanUrl && (
        <button
          type="button"
          onClick={onScan}
          className="group relative hidden h-24 w-20 shrink-0 overflow-hidden rounded-lg border bg-muted sm:block"
          aria-label={`Open the scan: ${title}`}
        >
          {/* eslint-disable-next-line @next/next/no-img-element -- signed link to a local file */}
          <img src={scanUrl} alt="" className="size-full object-cover transition group-hover:scale-105" />
          <span className="absolute inset-x-0 bottom-0 bg-black/55 py-0.5 text-center text-[10px] text-white">Scan</span>
        </button>
      )}
    </li>
  );
}

/** Documents for today's visit (referral, triage, today's results). */
export function TodayDocuments({ c }: { c: CaseChart }) {
  if (!c.chart.length) return null;
  return (
    <section>
      <h2 className="flex items-center gap-2 text-lg font-semibold">
        <FileText aria-hidden className="size-5 text-primary" />
        For today&rsquo;s visit
      </h2>
      <ol className="mt-3 space-y-3" lang={c.language}>
        {c.chart.map((item) => (
          <DocumentItem key={item.id} kind={item.kind} title={item.title} content={item.content} />
        ))}
      </ol>
    </section>
  );
}

/** A returning patient's earlier records, newest first as written, with scans. */
export function EarlierRecords({ c }: { c: CaseChart }) {
  const [open, setOpen] = useState<{ url: string; title: string } | null>(null);
  if (!c.records.length) return null;
  return (
    <section>
      <h2 className="flex items-center gap-2 text-lg font-semibold">
        <History aria-hidden className="size-5 text-primary" />
        Earlier records
      </h2>
      <p className="mt-1 text-sm text-muted-foreground">From the patient&rsquo;s file. Scans open larger.</p>
      <ol className="mt-3 space-y-3" lang={c.language}>
        {c.records.map((r) => (
          <DocumentItem
            key={r.id}
            kind={r.kind}
            title={r.title}
            content={r.content}
            when={r.when}
            scanUrl={r.scan_url}
            onScan={() => r.scan_url && setOpen({ url: r.scan_url, title: r.title })}
          />
        ))}
      </ol>
      {open && <ImageViewer url={open.url} title={open.title} onClose={() => setOpen(null)} />}
    </section>
  );
}

/** Full-screen view of a scan or image; Escape or a click outside closes it. */
export function ImageViewer({ url, title, onClose }: { url: string; title: string; onClose: () => void }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={title}
      className="fixed inset-0 z-50 flex flex-col items-center justify-center gap-3 bg-black/80 p-4"
      onClick={onClose}
    >
      <div className="flex w-full max-w-4xl items-center justify-between text-white">
        <p className="font-medium">{title}</p>
        <button type="button" onClick={onClose} aria-label="Close" className="rounded-full p-1.5 hover:bg-white/15">
          <X className="size-5" />
        </button>
      </div>
      {/* eslint-disable-next-line @next/next/no-img-element -- signed link to a local file */}
      <img
        src={url}
        alt={title}
        className="max-h-[85vh] max-w-full rounded-lg bg-white object-contain"
        onClick={(e) => e.stopPropagation()}
      />
    </div>
  );
}
