"use client";

import Link from "next/link";
import { use, useEffect, useRef, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useCamera } from "@/lib/useMedia";
import { useRealtimeSession } from "@/lib/useRealtimeSession";
import { Button, buttonVariants } from "@/components/ui/button";
import { FeedbackPanel } from "@/components/interview/feedback-panel";
import { RecordingPlayer } from "@/components/audio/recording-player";
import type { Recording } from "@/lib/callRecorder";
import { saveRecording } from "@/lib/saveRecording";
import { AskColleague } from "@/components/peer/ask-colleague";
import { PreJoin } from "@/components/interview/call/pre-join";
import { CallView } from "@/components/interview/call/call-view";

/** Live interview: pre-join (Zoom style) -> call -> results. */
export default function InterviewSessionPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id: sessionId } = use(params);
  const info = useQuery({
    queryKey: ["session-info", sessionId],
    queryFn: () => api.getSessionInfo(sessionId),
  });
  const call = useRealtimeSession(sessionId);
  // One camera stream for pre-join and the call; only shown locally.
  const camera = useCamera();
  const [cameraId, setCameraId] = useState<string | null>(null);
  const [micId, setMicId] = useState<string | null>(null);
  // On by default: the video stays in this browser; saving it is a separate choice after the call.
  const [recordVideo, setRecordVideo] = useState(true);
  // The video recorder reads the camera every frame; toggling it mid-call shows up.
  const cameraRef = useRef<MediaStream | null>(null);
  useEffect(() => {
    cameraRef.current = camera.stream;
  }, [camera.stream]);

  if (info.isLoading) {
    return <p className="mx-auto max-w-5xl px-6 py-10 text-sm text-muted-foreground">Loading…</p>;
  }
  if (info.error || !info.data) {
    return (
      <div className="mx-auto max-w-5xl px-6 py-10">
        <p className="text-destructive">This interview could not be found.</p>
        <Link href="/interview" className="underline">
          Start a new interview
        </Link>
      </div>
    );
  }

  const inCall = call.status === "fetching-token" || call.status === "connecting" || call.status === "connected";

  if (inCall) {
    return (
      <CallView
        info={info.data}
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
        sharedMaterial={call.sharedMaterial}
        onLeave={call.end}
        // The camera must not stay on after the call, however it ended.
        onExit={camera.stop}
      />
    );
  }

  if (call.status === "ended") {
    return <AfterCall sessionId={sessionId} call={call} companyName={info.data.company_name} />;
  }

  return (
    <div className="mx-auto max-w-5xl px-6 py-10">
      {info.data.ended ? (
        <div className="space-y-2">
          <p>This interview has already ended.</p>
          <Link href="/interview" className="underline">
            Start a new interview
          </Link>
        </div>
      ) : (
        <PreJoin
          info={info.data}
          camera={camera}
          cameraId={cameraId}
          onCameraId={setCameraId}
          micId={micId}
          onMicId={setMicId}
          joining={false}
          error={call.status === "error" ? call.errorMsg : null}
          recordVideo={recordVideo}
          onRecordVideo={setRecordVideo}
          onJoin={() =>
            void call.start({
              micDeviceId: micId,
              video: recordVideo
                ? { interviewerName: info.data.interviewer.name, getCameraStream: () => cameraRef.current }
                : null,
            })
          }
        />
      )}
    </div>
  );
}

function AfterCall({
  sessionId,
  call,
  companyName,
}: {
  sessionId: string;
  call: ReturnType<typeof useRealtimeSession>;
  companyName: string;
}) {
  const feedback = useMutation({ mutationFn: () => api.createInterviewFeedback(sessionId) });
  const [showTranscript, setShowTranscript] = useState(false);
  const lines = call.transcript.filter((l) => !(l.done && l.text === ""));

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-6 py-10">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">Interview complete</h1>
        <Link href="/interview">
          <Button variant="outline">New interview</Button>
        </Link>
      </div>

      <div className="rounded-lg border bg-muted/40 p-4 text-sm">
        {call.saveState === "saving" && <p className="text-muted-foreground">Saving your interview…</p>}
        {call.saveState === "saved" && !feedback.data && (
          <div className="flex flex-wrap items-center gap-3">
            <Button onClick={() => feedback.mutate()} disabled={feedback.isPending}>
              {feedback.isPending ? "Analyzing your interview…" : "Get feedback"}
            </Button>
            {feedback.isPending && (
              <span className="text-muted-foreground">This usually takes 20 to 40 seconds.</span>
            )}
          </div>
        )}
        {call.saveState === "saved" && feedback.data && <p>Your feedback is below.</p>}
        {feedback.error && <p className="mt-2 text-destructive">{(feedback.error as Error).message}</p>}
        {call.saveState === "error" && (
          <div className="flex items-center gap-3">
            <p className="text-destructive">Your interview could not be saved.</p>
            <Button size="sm" variant="outline" onClick={call.retrySave}>
              Try again
            </Button>
          </div>
        )}
      </div>

      {call.recording && (
        <RecordingBlock
          recording={call.recording}
          companyName={companyName}
          sessionId={sessionId}
          interviewSaved={call.saveState === "saved"}
        />
      )}

      {feedback.data && <FeedbackPanel data={feedback.data} />}

      {call.saveState === "saved" && <AskColleague sessionId={sessionId} />}

      <div>
        <Button variant="ghost" size="sm" onClick={() => setShowTranscript((s) => !s)}>
          {showTranscript ? "Hide transcript" : "Show transcript"}
        </Button>
        {showTranscript && (
          <div className="mt-2 space-y-2 rounded-lg border bg-muted/30 p-4 text-sm">
            {lines.length === 0 && <p className="text-muted-foreground">No transcript.</p>}
            {lines.map((line) => (
              <p key={line.id}>
                <span className="font-medium">{line.role === "user" ? "You" : "Interviewer"}:</span>{" "}
                {line.text}
                {line.interrupted && <span className="ml-1 text-xs text-muted-foreground">(interrupted)</span>}
              </p>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

/** Watch or listen to the call, download it, or save it to the history (opt-in). */
function RecordingBlock({
  recording,
  companyName,
  sessionId,
  interviewSaved,
}: {
  recording: Recording;
  companyName: string;
  sessionId: string;
  /** The recording belongs to the saved interview, so it can only be saved after it. */
  interviewSaved: boolean;
}) {
  const [progress, setProgress] = useState(0);
  const save = useMutation({ mutationFn: () => saveRecording(sessionId, recording.url, setProgress) });
  const extension = recording.mimeType.includes("mp4")
    ? "mp4"
    : recording.kind === "video"
      ? "webm"
      : "weba";
  const date = new Date().toISOString().slice(0, 10);
  const fileName = `interview-${companyName.toLowerCase().replace(/[^a-z0-9]+/g, "-")}-${date}.${extension}`;

  return (
    <div className="space-y-3 rounded-lg border bg-card p-4">
      {recording.kind === "video" ? (
        <>
          <p className="text-sm font-medium">Watch your interview</p>
          <video controls playsInline src={recording.url} className="w-full rounded-lg bg-black" />
        </>
      ) : (
        <RecordingPlayer src={recording.url} label="Listen to your interview" />
      )}
      <div className="flex flex-wrap items-center gap-3">
        {save.isSuccess ? (
          <span className="text-sm">
            Saved in your history.{" "}
            <Link href={`/history/${encodeURIComponent(sessionId)}`} className="underline">
              Open it
            </Link>
          </span>
        ) : (
          <Button size="sm" disabled={!interviewSaved || save.isPending} onClick={() => save.mutate()}>
            {save.isPending
              ? `Saving… ${Math.round(progress * 100)}%`
              : save.isError
                ? "Try again"
                : "Save recording in my history"}
          </Button>
        )}
        <a href={recording.url} download={fileName} className={buttonVariants({ variant: "outline", size: "sm" })}>
          Download {recording.kind === "video" ? "video" : "audio"}
        </a>
      </div>
      {save.isError && <p className="text-xs text-destructive">{(save.error as Error).message}</p>}
      <p className="text-xs text-muted-foreground">
        {save.isSuccess
          ? "Only you and colleagues you ask for feedback can watch it. It is deleted with the interview, after your keep time or when you delete it."
          : "Only in this browser unless you save it. Download or save it before leaving or reloading this page."}
        {recording.truncated && " The recording stopped after 60 minutes."}
      </p>
    </div>
  );
}
