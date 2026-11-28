"use client";

import { useEffect, useRef } from "react";
import { Clock, Languages, Mic, MicOff, Phone, Video, VideoOff } from "lucide-react";
import type { PatientSessionInfo } from "@/lib/api";
import { useMediaDevices, useMicLevel } from "@/lib/useMedia";
import { Button } from "@/components/ui/button";
import { Tile } from "@/components/call/tiles";
import { PatientAvatar } from "@/components/cases/patient-avatar";
import { SpecialtyTag } from "@/components/cases/case-meta";

type Camera = {
  stream: MediaStream | null;
  on: boolean;
  error: string | null;
  start: (deviceId?: string | null) => Promise<void>;
  stop: () => void;
};

export type RecordChoice = "none" | "audio" | "video";

/** Before the call, like a video-call app: camera preview, microphone check, devices, recording. */
export function WaitingRoom({
  data,
  camera,
  cameraId,
  onCameraId,
  micId,
  onMicId,
  record,
  onRecord,
  joining,
  error,
  onJoin,
}: {
  data: PatientSessionInfo;
  camera: Camera;
  cameraId: string | null;
  onCameraId: (id: string | null) => void;
  micId: string | null;
  onMicId: (id: string | null) => void;
  record: RecordChoice;
  onRecord: (choice: RecordChoice) => void;
  joining: boolean;
  error: string | null;
  onJoin: () => void;
}) {
  const c = data.case;
  const devices = useMediaDevices();
  // Like a video-call app: try the camera right away (the browser asks once); one click turns it off.
  const autoStarted = useRef(false);
  useEffect(() => {
    if (autoStarted.current) return;
    autoStarted.current = true;
    void camera.start(cameraId).then(() => devices.refresh());
    // Run once on mount only.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  // The microphone check runs until joining; the call then opens the microphone itself.
  const mic = useMicLevel(!joining, micId);

  const toggleCamera = async () => {
    if (camera.on) camera.stop();
    else {
      await camera.start(cameraId);
      void devices.refresh(); // labels appear after permission
    }
  };

  return (
    <div className="mx-auto grid max-w-6xl gap-6 px-6 py-8 lg:grid-cols-[3fr_2fr]">
      <div className="space-y-3">
        <Tile name="You" speaking={mic.level > 0.15} stream={camera.stream} mirrored className="aspect-video" />
        <div className="flex flex-wrap items-center gap-3">
          <Button type="button" variant={camera.on ? "outline" : "default"} onClick={toggleCamera}>
            {camera.on ? <VideoOff aria-hidden className="size-4" /> : <Video aria-hidden className="size-4" />}
            {camera.on ? "Turn camera off" : "Turn camera on"}
          </Button>
          <MicMeter level={mic.level} />
        </div>
        <p className="text-sm text-muted-foreground">
          Your camera is only shown to you, like a mirror. It is never sent to the patient. Watching yourself helps
          with eye contact and posture.
        </p>
        {(camera.error || mic.error) && <p className="text-sm text-destructive">{camera.error ?? mic.error}</p>}
        <div className="grid gap-3 sm:grid-cols-2">
          <DeviceSelect label="Microphone" devices={devices.microphones} value={micId} onChange={onMicId} />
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

      <section className="space-y-5 rounded-3xl border bg-card p-6 shadow-sm">
        <div className="flex items-center gap-4">
          <span className="relative">
            <span aria-hidden className="absolute -inset-1.5 rounded-full bg-primary/15 motion-safe:animate-pulse" />
            <PatientAvatar caseId={c.id} name={c.patient_name} size="lg" className="relative" />
          </span>
          <div>
            <p className="text-sm text-muted-foreground">Waiting room</p>
            <h1 className="text-xl font-bold">{c.patient_name} is waiting</h1>
            <SpecialtyTag c={c} />
          </div>
        </div>
        <ul className="space-y-1.5 text-sm text-muted-foreground">
          <li className="flex items-center gap-2">
            <Languages aria-hidden className="size-4" />
            Consultation in {data.language === "de" ? "German" : "English"}
          </li>
          <li className="flex items-center gap-2">
            <Clock aria-hidden className="size-4" />
            Up to {data.duration_minutes} minutes; you end the call when you are done
          </li>
          <li className="flex items-center gap-2">
            <Mic aria-hidden className="size-4" />
            Headphones help: the patient&rsquo;s voice then does not reach your microphone
          </li>
        </ul>

        <fieldset className="space-y-1.5 text-sm">
          <legend className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Record this call</legend>
          {(
            [
              ["none", "Don't record"],
              ["video", "Video: the patient and you side by side, both voices"],
              ["audio", "Audio only: both voices"],
            ] as [RecordChoice, string][]
          ).map(([value, label]) => (
            <label key={value} className="flex items-start gap-2">
              <input
                type="radio"
                name="record"
                className="mt-0.5 accent-[var(--primary)]"
                checked={record === value}
                onChange={() => onRecord(value)}
              />
              {label}
            </label>
          ))}
          <p className="text-xs text-muted-foreground">
            Recorded in this browser and saved in your History when the call ends, with the transcript and feedback.
            You can delete it there; tutors you share the conversation with can watch it.
          </p>
        </fieldset>

        {error && <p className="text-sm text-destructive">{error}</p>}
        <Button size="lg" className="w-full" disabled={joining} onClick={onJoin}>
          <Phone aria-hidden className="size-4" />
          {joining ? "Joining…" : "Join the call"}
        </Button>
      </section>
    </div>
  );
}

function MicMeter({ level }: { level: number }) {
  const bars = 8;
  const lit = Math.round(level * bars);
  return (
    <div className="flex items-center gap-2 text-sm text-muted-foreground" aria-label="Microphone level">
      {level > 0 ? <Mic aria-hidden className="size-4" /> : <MicOff aria-hidden className="size-4" />}
      <div className="flex h-4 items-end gap-0.5">
        {Array.from({ length: bars }, (_, i) => (
          <span
            key={i}
            className={`w-1.5 rounded-sm transition-colors ${i < lit ? "bg-success" : "bg-muted"}`}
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
        className="mt-1 w-full rounded-lg border bg-background px-2 py-1.5"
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
