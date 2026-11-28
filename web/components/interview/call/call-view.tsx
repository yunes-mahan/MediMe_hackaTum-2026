"use client";

import { useEffect, useRef, useState } from "react";
import { ArrowLeftRight, Captions, CaptionsOff, Mic, MicOff, PhoneOff, Video, VideoOff } from "lucide-react";
import type { QuestionMaterial, SessionInfo } from "@/lib/api";
import { useImageUrl } from "@/lib/useImageUrl";
import { CodeBlock } from "@/components/questions/code-block";
import type { TranscriptLine } from "@/lib/transcript";
import { Tile } from "@/components/interview/call/tiles";
import { PanelBoundary } from "@/components/interview/call/panel-boundary";

/** The live call: interviewer tile, self-view, control bar, optional captions. */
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
  sharedMaterial = null,
}: {
  info: SessionInfo;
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
  /** Runs when the call screen closes for any reason (Leave, interviewer ends, error). */
  onExit: () => void;
  recordingVideo?: boolean;
  /** Image the interviewer is presenting; takes the main stage like a shared screen. */
  sharedMaterial?: QuestionMaterial | null;
}) {
  const [captions, setCaptions] = useState(false);
  // Swap who is big: some people prefer watching themselves while answering.
  // Presented material owns the stage, so swapping pauses while it is shown.
  const [swapped, setSwapped] = useState(false);
  const canSwap = !sharedMaterial;
  const selfOnStage = swapped && canSwap;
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
          {info.company_name} · {info.role_title}
        </span>
        <span className="flex items-center gap-2 text-white/80">
          {connected ? (
            <>
              {recordingVideo && (
                <span className="rounded bg-red-600 px-1.5 py-0.5 text-xs font-semibold tracking-wide">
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
          {sharedMaterial ? (
            <>
              <PanelBoundary
                name="shared material"
                fallback={
                  <div className="grid size-full place-items-center rounded-xl bg-slate-900 text-sm text-white/60">
                    This could not be shown.
                  </div>
                }
              >
                <figure className="flex size-full flex-col overflow-hidden rounded-xl bg-slate-900 ring-1 ring-white/10">
                  <figcaption className="px-3 py-1.5 text-xs text-white/70">
                    {info.interviewer.name} is presenting
                  </figcaption>
                  {/* Image and code side by side when there is room, else stacked. */}
                  <div
                    className={`grid min-h-0 flex-1 gap-3 p-3 ${
                      sharedMaterial.image_id && sharedMaterial.code ? "md:grid-cols-2" : ""
                    }`}
                  >
                    {sharedMaterial.image_id && (
                      <div className="grid min-h-0 place-items-center">
                        <StageImage imageId={sharedMaterial.image_id} />
                      </div>
                    )}
                    {sharedMaterial.code && (
                      <div className="min-h-0 self-center overflow-y-auto">
                        <CodeBlock code={sharedMaterial.code} language={sharedMaterial.code_language} size="stage" />
                      </div>
                    )}
                  </div>
                </figure>
              </PanelBoundary>
              {/* Interviewer moves to a small tile while presenting. */}
              {/* Position lives on a wrapper: Tile itself is position: relative. */}
              <div className="absolute right-3 top-10 w-36 max-w-[35%] shadow-lg sm:w-56">
                <Tile
                  name={info.interviewer.name}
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
          ) : (
            <Tile
              name={info.interviewer.name}
              speaking={aiSpeaking}
              className="size-full"
            />
          )}
          {/* Picture-in-picture bottom right: you, or the interviewer after a swap. Click to swap. */}
          <div className="absolute bottom-3 right-3 w-36 max-w-[35%] shadow-lg sm:w-56">
            {selfOnStage ? (
              <button
                type="button"
                onClick={swapView}
                aria-label={`Make ${info.interviewer.name} big`}
                title="Swap view"
                className="block w-full rounded-xl focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
              >
                <Tile
                  name={info.interviewer.name}
                  speaking={aiSpeaking}
                  size="sm"
                  className="aspect-video w-full"
                />
              </button>
            ) : (
              <button
                type="button"
                onClick={swapView}
                disabled={!canSwap}
                aria-label="Make yourself big"
                title={canSwap ? "Swap view" : undefined}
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
        {captions && (
          <PanelBoundary
            name="captions"
            fallback={
              <aside className="hidden w-80 shrink-0 rounded-xl bg-slate-900 p-3 text-sm text-white/60 md:block">
                Captions are not available right now. The interview continues.
              </aside>
            }
          >
            <CaptionsPanel transcript={transcript} interviewer={info.interviewer.name} />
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
        <ControlButton
          label={captions ? "Hide captions" : "Show captions"}
          active={captions}
          onClick={() => setCaptions((c) => !c)}
          icon={captions ? <Captions className="size-5" /> : <CaptionsOff className="size-5" />}
        />
        <button
          type="button"
          onClick={swapView}
          disabled={!canSwap}
          aria-label={selfOnStage ? `Make ${info.interviewer.name} big` : "Make yourself big"}
          title={canSwap ? "Swap view" : "Not while the interviewer is presenting"}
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

/** The shared image on the call stage, loaded with the sign-in token. */
function StageImage({ imageId }: { imageId: string }) {
  const { url, error } = useImageUrl(imageId);
  if (error) return <p className="text-sm text-white/60">The image could not be loaded.</p>;
  if (!url) return <div aria-hidden className="h-48 w-72 animate-pulse rounded bg-white/10" />;
  // eslint-disable-next-line @next/next/no-img-element -- local object URL, not optimizable by next/image
  return <img src={url} alt="Image for the current question" className="max-h-full max-w-full rounded bg-white object-contain" />;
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

/** Elapsed time, and the planned length for timed interviews ("12:34 / 20:00"). */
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
  interviewer,
}: {
  transcript: TranscriptLine[];
  interviewer: string;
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
              {line.role === "user" ? "You" : interviewer}:
            </span>{" "}
            <span className={line.done ? "" : "text-white/60"}>{line.text || "…"}</span>
            {line.interrupted && <span className="ml-1 text-xs text-white/40">(interrupted)</span>}
          </p>
        ))}
      </div>
    </aside>
  );
}
