"use client";

import { GoodToKnow } from "@/components/catalog/good-to-know";
import { VideoShelf } from "@/components/videos/video-shelf";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Mic, MicOff, Video, VideoOff } from "lucide-react";
import { LANGUAGES, type SessionInfo } from "@/lib/api";
import { useMediaDevices, useMicLevel } from "@/lib/useMedia";
import { Button } from "@/components/ui/button";
import { Tile } from "@/components/interview/call/tiles";

type Camera = {
  stream: MediaStream | null;
  on: boolean;
  error: string | null;
  start: (deviceId?: string | null) => Promise<void>;
  stop: () => void;
};

/** Zoom-style "before you join": camera choice, mic check, interview details. */
export function PreJoin({
  info,
  camera,
  cameraId,
  onCameraId,
  micId,
  onMicId,
  joining,
  error,
  onJoin,
  recordVideo,
  onRecordVideo,
}: {
  info: SessionInfo;
  camera: Camera;
  cameraId: string | null;
  onCameraId: (id: string | null) => void;
  micId: string | null;
  onMicId: (id: string | null) => void;
  joining: boolean;
  error: string | null;
  onJoin: () => void;
  recordVideo: boolean;
  onRecordVideo: (v: boolean) => void;
}) {
  const devices = useMediaDevices();

  // Like Zoom: try the camera right away (the browser asks once); one click turns it off.
  const autoStarted = useRef(false);
  useEffect(() => {
    if (autoStarted.current) return;
    autoStarted.current = true;
    void camera.start(cameraId).then(() => devices.refresh());
    // Run once on mount only.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const [unsupportedBrowser] = useState(() => isUntestedBrowser());
  // The mic check runs until joining; the call then opens the microphone itself.
  const mic = useMicLevel(!joining, micId);

  const toggleCamera = async () => {
    if (camera.on) camera.stop();
    else {
      await camera.start(cameraId);
      void devices.refresh(); // labels appear after permission
    }
  };

  return (
    <div className="grid gap-8 lg:grid-cols-[3fr_2fr]">
      <div className="space-y-3">
        <Tile
          name="You"
          speaking={mic.level > 0.15}
          stream={camera.stream}
          mirrored
          className="aspect-video"
        />
        <div className="flex flex-wrap items-center gap-3">
          <Button type="button" variant={camera.on ? "outline" : "default"} onClick={toggleCamera}>
            {camera.on ? <VideoOff className="size-4" /> : <Video className="size-4" />}
            {camera.on ? "Turn camera off" : "Turn camera on"}
          </Button>
          <MicMeter level={mic.level} />
        </div>
        <p className="text-sm text-muted-foreground">
          Your camera is only shown to you, like a mirror. It is never sent to the interviewer
          and never recorded. We suggest turning it on: watching yourself helps with eye
          contact and posture, like in a real video interview.
        </p>
        {(camera.error || mic.error) && (
          <p className="text-sm text-destructive">{camera.error ?? mic.error}</p>
        )}
        <div className="grid gap-3 sm:grid-cols-2">
          <DeviceSelect
            label="Microphone"
            devices={devices.microphones}
            value={micId}
            onChange={onMicId}
          />
          <DeviceSelect
            label="Camera"
            devices={devices.cameras}
            value={cameraId}
            onChange={(id) => {
              onCameraId(id);
              if (camera.on) void camera.start(id);
            }}
          />
        </div>
      </div>

      <div className="space-y-4">
        <div>
          <p className="text-sm text-muted-foreground">Interview with</p>
          <h1 className="text-2xl font-bold">{info.interviewer.name}</h1>
          <p className="text-muted-foreground">
            {info.interviewer.title} · {info.company_name}
          </p>
        </div>
        <dl className="space-y-2 rounded-lg border p-4 text-sm">
          <Row label="Role" value={info.role_title} />
          <Row label="Language" value={LANGUAGES[info.language]} />
          {info.duration_minutes ? (
            <Row label="Length" value={`About ${info.duration_minutes} minutes`} />
          ) : (
            <Row label="Main questions" value={String(info.question_count)} />
          )}
        </dl>
        <p className="text-sm">
          This interview is in <span className="font-medium">{LANGUAGES[info.language]}</span>.{" "}
          <Link
            href={`/interview/${encodeURIComponent(info.company_name)}/${encodeURIComponent(info.role_id)}`}
            className="underline"
          >
            Change
          </Link>
        </p>
        <div className="space-y-2 rounded-lg border bg-muted/40 p-4 text-sm">
          <p className="font-medium">Before you start</p>
          <ul className="list-disc space-y-1 pl-5 text-muted-foreground">
            <li>
              Find a quiet place where you will not be disturbed, and stay focused as in a real
              interview.
            </li>
            <li>
              Headphones help: they stop the interviewer&rsquo;s voice from reaching your microphone
              and interrupting them.
            </li>
            <li>Your browser will ask for microphone permission.</li>
            <li>
              {info.interviewer.name} introduces themselves, asks about you, then asks{" "}
              {info.question_count} main question{info.question_count === 1 ? "" : "s"}.
            </li>
            <li>Take your time to think. Short pauses are fine.</li>
            <li>You can click &ldquo;Leave&rdquo; any time to stop.</li>
            <li>Live captions are off, like in a real interview. You can turn them on.</li>
            <li>Your voice is recorded only in this browser so you can listen back afterwards.</li>
          </ul>
          {unsupportedBrowser && (
            <p className="text-amber-700 dark:text-amber-400">
              You seem to be using Safari or Firefox, which are not tested yet. Chrome or Edge
              work best.
            </p>
          )}
        </div>
        <GoodToKnow roleId={info.role_id} items={info.good_to_know} />
        <VideoShelf company={info.company_name} />
        <label className="flex items-start gap-2 rounded-lg border p-3 text-sm">
          <input
            type="checkbox"
            checked={recordVideo}
            onChange={(e) => onRecordVideo(e.target.checked)}
            className="mt-0.5"
          />
          <span>
            <span className="font-medium">Record this interview as a video</span>
            <span className="block text-muted-foreground">
              You and the interviewer, side by side, with both voices. Kept only in this browser;
              you can watch and download it afterwards. Nothing else on your screen is recorded.
            </span>
          </span>
        </label>
        {error && <p className="text-sm text-destructive">{error}</p>}
        <Button size="lg" className="w-full" disabled={joining} onClick={onJoin}>
          {joining ? "Joining…" : "Join interview"}
        </Button>
      </div>
    </div>
  );
}

function MicMeter({ level }: { level: number }) {
  const bars = 8;
  const lit = Math.round(level * bars);
  return (
    <div className="flex items-center gap-2 text-sm text-muted-foreground" aria-label="Microphone level">
      {level > 0 ? <Mic className="size-4" /> : <MicOff className="size-4" />}
      <div className="flex h-4 items-end gap-0.5">
        {Array.from({ length: bars }, (_, i) => (
          <span
            key={i}
            className={`w-1.5 rounded-sm transition-colors ${i < lit ? "bg-emerald-500" : "bg-muted"}`}
            style={{ height: `${30 + (i / bars) * 70}%` }}
          />
        ))}
      </div>
      <span>Say something to test your microphone</span>
    </div>
  );
}

function DeviceSelect({
  label,
  devices,
  value,
  onChange,
}: {
  label: string;
  devices: MediaDeviceInfo[];
  value: string | null;
  onChange: (id: string | null) => void;
}) {
  if (devices.length === 0) return null;
  return (
    <label className="text-sm">
      <span className="font-medium">{label}</span>
      <select
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value || null)}
        className="mt-1 w-full rounded border bg-background px-2 py-1.5"
      >
        <option value="">Default</option>
        {devices.map((d, i) => (
          <option key={d.deviceId} value={d.deviceId}>
            {d.label || `${label} ${i + 1}`}
          </option>
        ))}
      </select>
    </label>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="font-medium">{value}</dd>
    </div>
  );
}

/** Safari and Firefox are not tested yet (Chrome and Edge are). */
function isUntestedBrowser(): boolean {
  if (typeof navigator === "undefined") return false;
  const ua = navigator.userAgent;
  const chromium = /Chrome|Chromium|Edg\//.test(ua);
  return /Firefox\//.test(ua) || (/Safari\//.test(ua) && !chromium);
}
