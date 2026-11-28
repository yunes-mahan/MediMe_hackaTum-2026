"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { ArrowLeftRight, Captions, CaptionsOff, FolderOpen, Mic, MicOff, PhoneOff, StickyNote, Video, VideoOff } from "lucide-react";
import type { TranscriptLine } from "@/lib/transcript";
import type { Finding } from "@/lib/api";
import { FindingStage } from "@/components/call/finding-stage";
import { Tile } from "@/components/call/tiles";
import { PanelBoundary } from "@/components/call/panel-boundary";

/** What the call screen needs: a heading and who is on the other side. */
export type CallInfo = {
  title: string;
  subtitle: string;
  duration_minutes: number | null;
  patient: { name: string; portrait?: string | null };
};

/** The live call: patient tile, self-view, control bar, optional captions. */
export function CallView({
  info,
  status,
  aiSpeaking,
  userSpeaking,
  muted,
  onMuted,
  cameraStream,
  cameraOn,
  onToggleCamera,
  transcript,
  onLeave,
  onExit,
  recordingVideo = false,
  recordingAudio = false,
  finding = null,
  onCloseFinding,
  renderDocuments,
  renderNotes,
  notesOpenAtStart = false,
  patientStage,
}: {
  info: CallInfo;
  status: string;
  aiSpeaking: boolean;
  userSpeaking: boolean;
  muted: boolean;
  onMuted: (muted: boolean) => void;
  cameraStream: MediaStream | null;
  cameraOn: boolean;
  onToggleCamera: () => void;
  transcript: TranscriptLine[];
  onLeave: () => void;
  /** Runs when the call screen closes for any reason (Leave, connection lost, error). */
  onExit: () => void;
  recordingVideo?: boolean;
  recordingAudio?: boolean;
  /** What the patient is showing (examination image or sound); it takes the stage. */
  finding?: Finding | null;
  onCloseFinding?: () => void;
  /** The patient file (folder window), opened from the control bar over the stage. */
  renderDocuments?: (close: () => void) => ReactNode;
  /** The student's sticky note, shown on the left. */
  renderNotes?: (close: () => void) => ReactNode;
  notesOpenAtStart?: boolean;
  /** The patient as a 3D avatar, instead of the portrait on the stage. Stays mounted (no reload). */
  patientStage?: ReactNode;
}) {
  const [docsOpen, setDocsOpen] = useState(false);
  const [notesOpen, setNotesOpen] = useState(notesOpenAtStart);
  const [captions, setCaptions] = useState(false);
  // Swap who is big: some people prefer watching themselves while answering.
  const [swapped, setSwapped] = useState(false);
  const selfOnStage = swapped;
  const swapView = () => setSwapped((s) => !s);
  const onExitRef = useRef(onExit);
  useEffect(() => {
    onExitRef.current = onExit;
  }, [onExit]);
  const mountedRef = useRef(false);
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      // React Strict Mode (dev) unmounts and immediately remounts once; only
      // treat it as an exit if the call screen stays unmounted.
      setTimeout(() => {
        if (!mountedRef.current) onExitRef.current();
      }, 0);
    };
  }, []);
  const connected = status === "connected";

  return (
    // Covers the whole window like a call app, so nothing (site header/footer,
    // page scroll) can push the stage or the self-view off screen.
    <div className="fixed inset-0 z-50 flex flex-col bg-slate-950 text-white">
      <header className="flex items-center justify-between px-4 py-2 text-sm">
        <span className="text-white/80">
          {info.title} · {info.subtitle}
        </span>
        <span className="flex items-center gap-2 text-white/80">
          {connected ? (
            <>
              {(recordingVideo || recordingAudio) && (
                <span className="rounded bg-red-600 px-1.5 py-0.5 text-xs font-semibold tracking-wide" title="This call is being recorded in your browser">
                  REC
                </span>
              )}
              <span className="size-2 rounded-full bg-red-500" aria-hidden />
              <CallTimer plannedMinutes={info.duration_minutes} />
            </>
          ) : (
            "Connecting…"
          )}
        </span>
      </header>

      <div className="relative flex min-h-0 flex-1 gap-3 px-4 pb-3">
        <div className="relative min-w-0 flex-1">
          {patientStage && (
            <div className={`absolute inset-0 ${finding || selfOnStage ? "invisible" : ""}`}>{patientStage}</div>
          )}
          {finding ? (
            <>
              <FindingStage finding={finding} patientName={info.patient.name} onClose={onCloseFinding} reserveRight />
              {/* The patient moves to a small tile while showing, like screen sharing. */}
              {/* Below the caption bar, so its Done button stays reachable. */}
              <div className="absolute right-3 top-14 w-36 max-w-[35%] shadow-lg sm:w-56">
                <Tile
                  name={info.patient.name}
                  portrait={info.patient.portrait}
                  speaking={aiSpeaking}
                  size="sm"
                  className="aspect-video w-full"
                />
              </div>
            </>
          ) : selfOnStage ? (
            <Tile
              name="You"
              speaking={userSpeaking && !muted}
              muted={muted}
              stream={cameraOn ? cameraStream : null}
              mirrored
              className="size-full"
            />
          ) : patientStage ? null : (
            <Tile
              name={info.patient.name}
              portrait={info.patient.portrait}
              speaking={aiSpeaking}
              className="size-full"
            />
          )}
          {/* Picture-in-picture bottom right: you, or the patient after a swap. Click to swap. */}
          <div className="absolute bottom-3 right-3 w-36 max-w-[35%] shadow-lg sm:w-56">
            {selfOnStage ? (
              <button
                type="button"
                onClick={swapView}
                aria-label={`Make ${info.patient.name} big`}
                title="Swap view"
                className="block w-full rounded-xl focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
              >
                <Tile
                  name={info.patient.name}
                  portrait={info.patient.portrait}
                  speaking={aiSpeaking}
                  size="sm"
                  className="aspect-video w-full"
                />
              </button>
            ) : (
              <button
                type="button"
                onClick={swapView}
                aria-label="Make yourself big"
                title="Swap view"
                className="block w-full rounded-xl focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white disabled:cursor-default"
              >
                <Tile
                  name="You"
                  speaking={userSpeaking && !muted}
                  muted={muted}
                  stream={cameraOn ? cameraStream : null}
                  mirrored
                  size="sm"
                  fitVideo
                  className="max-h-[40dvh] w-full"
                />
              </button>
            )}
          </div>
        </div>
        {docsOpen && renderDocuments && (
          <div className="absolute inset-x-4 bottom-3 top-0 z-20 flex">
            <PanelBoundary
              name="patient file"
              fallback={<div className="m-auto rounded-xl bg-slate-900 p-4 text-sm text-white/60">The patient file could not be shown.</div>}
            >
              {renderDocuments(() => setDocsOpen(false))}
            </PanelBoundary>
          </div>
        )}
        {notesOpen && renderNotes && (
          // With the patient file open, the note moves right so the folders stay visible.
          <div className={`absolute bottom-3 top-2 z-30 flex items-start ${docsOpen ? "right-6" : "left-6"}`}>
            <PanelBoundary name="notes" fallback={null}>
              {renderNotes(() => setNotesOpen(false))}
            </PanelBoundary>
          </div>
        )}
        {captions && (
          <PanelBoundary
            name="captions"
            fallback={
              <aside className="hidden w-80 shrink-0 rounded-xl bg-slate-900 p-3 text-sm text-white/60 md:block">
                Captions are not available right now. The call continues.
              </aside>
            }
          >
            <CaptionsPanel transcript={transcript} patient={info.patient.name} />
          </PanelBoundary>
        )}
      </div>

      <div className="flex items-center justify-center gap-3 border-t border-white/10 px-4 py-3">
        <ControlButton
          label={muted ? "Unmute" : "Mute"}
          active={!muted}
          onClick={() => onMuted(!muted)}
          icon={muted ? <MicOff className="size-5" /> : <Mic className="size-5" />}
        />
        <ControlButton
          label={cameraOn ? "Stop video" : "Start video"}
          active={cameraOn}
          onClick={onToggleCamera}
          icon={cameraOn ? <Video className="size-5" /> : <VideoOff className="size-5" />}
        />
        {renderDocuments && (
          <PanelButton label="Patient file" open={docsOpen} onClick={() => setDocsOpen((v) => !v)}>
            <FolderOpen className="size-5" />
          </PanelButton>
        )}
        {renderNotes && (
          <PanelButton label="Notes" open={notesOpen} onClick={() => setNotesOpen((v) => !v)}>
            <StickyNote className="size-5" />
          </PanelButton>
        )}
        <ControlButton
          label={captions ? "Hide captions" : "Show captions"}
          active={captions}
          onClick={() => setCaptions((c) => !c)}
          icon={captions ? <Captions className="size-5" /> : <CaptionsOff className="size-5" />}
        />
        <button
          type="button"
          onClick={swapView}
          aria-label={selfOnStage ? `Make ${info.patient.name} big` : "Make yourself big"}
          title="Swap view"
          className="grid size-11 place-items-center rounded-full bg-white/15 transition-colors hover:bg-white/25 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white disabled:cursor-not-allowed disabled:opacity-40"
        >
          <ArrowLeftRight className="size-5" />
        </button>
        <button
          type="button"
          onClick={onLeave}
          className="flex items-center gap-2 rounded-full bg-red-600 px-5 py-2.5 text-sm font-medium hover:bg-red-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
        >
          <PhoneOff className="size-5" />
          Leave
        </button>
      </div>
    </div>
  );
}

/** Opens or closes a panel; highlighted while open. */
function PanelButton({ label, open, onClick, children }: { label: string; open: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={open ? `Hide: ${label}` : label}
      aria-pressed={open}
      title={label}
      className={`flex h-11 items-center gap-2 rounded-full px-4 text-sm transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white ${
        open ? "bg-white text-slate-900" : "bg-white/15 hover:bg-white/25"
      }`}
    >
      {children}
      <span className="hidden sm:inline">{label}</span>
    </button>
  );
}

function ControlButton({
  label,
  active,
  onClick,
  icon,
}: {
  label: string;
  active: boolean;
  onClick: () => void;
  icon: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={label}
      aria-pressed={active}
      className={`grid size-11 place-items-center rounded-full transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white ${
        active ? "bg-white/15 hover:bg-white/25" : "bg-red-500/80 hover:bg-red-500"
      }`}
    >
      {icon}
    </button>
  );
}

/** Elapsed time and the planned length ("12:34 / 12:00"). */
function CallTimer({ plannedMinutes }: { plannedMinutes: number | null }) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const started = Date.now();
    const id = setInterval(() => setSeconds(Math.floor((Date.now() - started) / 1000)), 1000);
    return () => clearInterval(id);
  }, []);
  const fmt = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  return (
    <span className="tabular-nums">
      {fmt(seconds)}
      {plannedMinutes && <span className="text-white/50"> / {fmt(plannedMinutes * 60)}</span>}
    </span>
  );
}

function CaptionsPanel({
  transcript,
  patient,
}: {
  transcript: TranscriptLine[];
  patient: string;
}) {
  // Scroll only this panel; scrollIntoView would also scroll the call window.
  const panelRef = useRef<HTMLElement | null>(null);
  useEffect(() => {
    const panel = panelRef.current;
    if (panel) panel.scrollTo({ top: panel.scrollHeight, behavior: "smooth" });
  }, [transcript]);
  const lines = transcript.filter((l) => !(l.done && l.text === ""));
  return (
    <aside
      ref={panelRef}
      aria-label="Captions"
      className="hidden w-80 shrink-0 overflow-y-auto rounded-xl bg-slate-900 p-3 text-sm md:block"
    >
      {lines.length === 0 && <p className="text-white/50">Captions appear here.</p>}
      <div className="space-y-2">
        {lines.map((line) => (
          <p key={line.id}>
            <span className="font-medium text-white/70">
              {line.role === "user" ? "You" : patient}:
            </span>{" "}
            <span className={line.done ? "" : "text-white/60"}>{line.text || "…"}</span>
            {line.interrupted && <span className="ml-1 text-xs text-white/40">(interrupted)</span>}
          </p>
        ))}
      </div>
    </aside>
  );
}
