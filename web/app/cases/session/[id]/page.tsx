"use client";

import Link from "next/link";
import { use, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, type PatientSessionInfo } from "@/lib/api";
import { useCamera } from "@/lib/useMedia";
import { usePatientCall } from "@/lib/usePatientCall";
import { Button, buttonVariants } from "@/components/ui/button";
import { CallView, type CallInfo } from "@/components/call/call-view";
import { CaseFeedback } from "@/components/cases/case-feedback";
import { ShareWithTutor } from "@/components/cases/share-with-tutor";
import { PatientAvatar } from "@/components/cases/patient-avatar";
import { WaitingRoom, type RecordChoice } from "@/components/call/waiting-room";
import { LocalRecording, SavedRecordingView } from "@/components/call/recording-view";
import type { Recording } from "@/lib/callRecorder";
import { portraitUrl } from "@/lib/portraits";
import { formatDateTime } from "@/lib/format";
import { AppointmentSlip, HintLine } from "@/components/cases/patient-file";
import { FileExplorer } from "@/components/cases/file-explorer";
import { Avatar3D } from "@/components/call/avatar-3d";
import { NotesPad } from "@/components/call/notes-pad";
import { useCallNotes } from "@/lib/useCallNotes";

/** A voice call with a patient: ready -> call -> transcript and feedback. */
export default function PatientCallPage({ params }: { params: Promise<{ id: string }> }) {
  const { id: sessionId } = use(params);
  const info = useQuery({ queryKey: ["patient-session", sessionId], queryFn: () => api.patientSession(sessionId) });
  const call = usePatientCall(sessionId, { bodyLanguage: Boolean(info.data?.case.avatar) });
  const notes = useCallNotes(sessionId);
  const notesPad = (variant: "card" | "sticky", onClose?: () => void) => (
    <NotesPad
      notes={notes.notes}
      onChange={notes.setNotes}
      state={notes.state}
      fromPrevious={notes.fromPrevious}
      variant={variant}
      onClose={onClose}
    />
  );
  // Self-view only: the camera never leaves this browser.
  const camera = useCamera();
  const [cameraId, setCameraId] = useState<string | null>(null);
  const [micId, setMicId] = useState<string | null>(null);
  const [record, setRecord] = useState<RecordChoice>("video");
  const [showChart, setShowChart] = useState(false);
  // No WebGL or the model failed: the call shows the portrait instead.
  const [avatarFailed, setAvatarFailed] = useState(false);

  if (info.isLoading) return <p className="mx-auto max-w-3xl px-6 py-10 text-sm text-muted-foreground">Loading…</p>;
  if (info.error || !info.data) {
    return (
      <div className="mx-auto max-w-3xl px-6 py-10">
        <p className="text-destructive">This conversation could not be found.</p>
        <Link href="/cases" className="underline">
          Pick a patient
        </Link>
      </div>
    );
  }
  const data = info.data;
  const inCall = call.status === "fetching-token" || call.status === "connecting" || call.status === "connected";

  if (inCall) {
    return (
      <CallView
        info={callInfo(data)}
        status={call.status}
        aiSpeaking={call.aiSpeaking}
        userSpeaking={call.userSpeaking}
        muted={call.muted}
        onMuted={call.setMuted}
        cameraStream={camera.stream}
        cameraOn={camera.on}
        onToggleCamera={() => (camera.on ? camera.stop() : void camera.start(cameraId))}
        transcript={call.transcript}
        recordingVideo={call.recordingVideo}
        recordingAudio={record === "audio"}
        finding={call.finding}
        onCloseFinding={call.closeFinding}
        onLeave={call.end}
        onExit={camera.stop}
        renderDocuments={(close) => <FileExplorer c={data.case} onClose={close} dark className="size-full" />}
        renderNotes={(close) => notesPad("sticky", close)}
        notesOpenAtStart={notes.notes.items.length > 0 || notes.notes.text.trim() !== ""}
        patientStage={
          data.case.avatar && !avatarFailed ? (
            <Avatar3D
              avatar={data.case.avatar}
              name={data.case.patient_name}
              stream={call.remoteStream}
              expression={call.expression}
              speaking={call.aiSpeaking}
              className="size-full"
              onError={() => setAvatarFailed(true)}
            />
          ) : undefined
        }
      />
    );
  }

  if (call.status === "ended" || data.ended) {
    return (
      <AfterCall
        data={data}
        lines={call.status === "ended" ? call.transcript.filter((l) => !(l.done && l.text === "")) : null}
        saveState={call.status === "ended" ? call.saveState : "saved"}
        onRetrySave={call.retrySave}
        notes={notes.loaded ? notesPad("card") : null}
        recording={call.recording}
        patientLeft={call.patientLeft}
      />
    );
  }

  const c = data.case;
  return (
    <>
      <WaitingRoom
        data={data}
        camera={camera}
        cameraId={cameraId}
        onCameraId={setCameraId}
        micId={micId}
        onMicId={setMicId}
        record={record}
        onRecord={setRecord}
        joining={false}
        error={call.status === "error" ? call.errorMsg : null}
        onJoin={() =>
          void call.start({
            micDeviceId: micId,
            record:
              record === "none"
                ? null
                : {
                    video: record === "video",
                    patientName: c.patient_name,
                    portrait: portraitUrl(c.id),
                    getCameraStream: () => camera.stream,
                  },
          })
        }
      />
      <section className="mx-auto mb-10 max-w-6xl space-y-4 px-6">
        {notesPad("card")}
        <HintLine c={c} />
        <Button variant="outline" size="sm" onClick={() => setShowChart((v) => !v)}>
          {showChart ? "Hide the patient file" : "Show the patient file again"}
        </Button>
        {showChart && (
          <div className="space-y-6">
            <AppointmentSlip c={c} />
            <FileExplorer c={c} className="h-[30rem]" />
          </div>
        )}
      </section>
    </>
  );
}

function callInfo(data: PatientSessionInfo): CallInfo {
  const c = data.case;
  return {
    title: c.title,
    subtitle: c.specialty.name_en,
    duration_minutes: data.duration_minutes,
    patient: { name: c.patient_name, portrait: portraitUrl(c.id) },
  };
}

function AfterCall({
  data,
  lines,
  saveState,
  onRetrySave,
  recording = null,
  patientLeft = false,
  notes = null,
}: {
  data: PatientSessionInfo;
  /** This call's transcript, when it just ended in this tab. */
  lines: { id: string; role: string; text: string; interrupted?: boolean }[] | null;
  saveState: "idle" | "saving" | "saved" | "error";
  onRetrySave: () => void;
  /** Made in this browser during the call that just ended. */
  recording?: Recording | null;
  /** The patient walked out because of the student's behaviour. */
  patientLeft?: boolean;
  /** The student's notes and checklist for this call. */
  notes?: React.ReactNode;
}) {
  const [showTranscript, setShowTranscript] = useState(false);
  const c = data.case;
  // Right after the call: this tab's lines; later (from the history): the saved transcript.
  const transcript = lines ?? data.transcript;
  return (
    <div className="mx-auto max-w-3xl space-y-6 px-6 py-10">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <PatientAvatar caseId={c.id} name={c.patient_name} size="lg" />
          <div>
            <p className="text-sm text-muted-foreground">
              {lines || !data.started_at ? "Conversation ended" : `Conversation of ${formatDateTime(data.started_at)}`}
            </p>
            <h1 className="text-2xl font-bold">{c.patient_name}</h1>
            <p lang={c.language} className="text-sm text-muted-foreground">{c.title}</p>
          </div>
        </div>
        <div className="flex gap-2">
          <Link href="/history" className={buttonVariants({ variant: "ghost" })}>
            History
          </Link>
          <Link href="/cases" className={buttonVariants({ variant: "outline" })}>
            Next patient
          </Link>
        </div>
      </div>
      {(patientLeft || data.end_reason === "patient_left") && (
        <p role="status" className="rounded-2xl border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive">
          {c.patient_name} left the consultation because of how they were spoken to. The feedback looks at this first.
        </p>
      )}
      {saveState === "saving" && <p className="text-sm text-muted-foreground">Saving the conversation…</p>}
      {saveState === "error" && (
        <div className="flex items-center gap-3 text-sm">
          <p className="text-destructive">The conversation could not be saved.</p>
          <Button size="sm" variant="outline" onClick={onRetrySave}>
            Try again
          </Button>
        </div>
      )}
      {saveState === "saved" && recording && !data.has_recording && (
        <LocalRecording sessionId={data.session_id} recording={recording} />
      )}
      {data.has_recording && <SavedRecordingView sessionId={data.session_id} />}
      {saveState === "saved" && <CaseFeedback sessionId={data.session_id} language={data.language} />}
      {saveState === "saved" && <VisitResults sessionId={data.session_id} />}
      {notes}
      {saveState === "saved" && <ShareWithTutor sessionId={data.session_id} />}
      {(lines || data.ended) && (
        <div>
          <Button variant="ghost" size="sm" onClick={() => setShowTranscript((s) => !s)}>
            {showTranscript ? "Hide transcript" : "Show transcript"}
          </Button>
          {showTranscript && (
            <div className="mt-2 space-y-2 rounded-2xl border bg-card p-4 text-sm">
              {transcript.length === 0 && <p className="text-muted-foreground">No transcript.</p>}
              {transcript.map((line) => (
                <p key={line.id}>
                  <span className="font-medium">{line.role === "user" ? "You" : c.patient_name}:</span> {line.text}
                  {line.interrupted && <span className="ml-1 text-xs text-muted-foreground">(interrupted)</span>}
                </p>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/** After the call: the patient file now includes the results of this visit (labs, imaging, the GP letter). */
function VisitResults({ sessionId }: { sessionId: string }) {
  // Loaded again after the end: the file shown before and during the call has no results.
  const fresh = useQuery({ queryKey: ["patient-session", sessionId, "after"], queryFn: () => api.patientSession(sessionId) });
  const c = fresh.data?.case;
  if (!c || !c.records.some((r) => r.after_call)) return null;
  return (
    <section>
      <h2 className="font-semibold">Results of this visit</h2>
      <p className="mb-3 text-sm text-muted-foreground">
        Tests and letters from this visit and the weeks after it, now in the patient file. Compare them with what you
        found out in the conversation.
      </p>
      <FileExplorer c={c} className="h-[34rem]" initialFolder="Results of this visit" />
    </section>
  );
}
