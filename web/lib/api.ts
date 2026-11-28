/**
 * Typed API client for the MediMe backend.
 */
import type { Expression } from "@/lib/avatar";


const API_URL = process.env.NEXT_PUBLIC_API_URL;

if (!API_URL) {
  throw new Error("NEXT_PUBLIC_API_URL is not set. Add it to .env.local");
}

// ---------- Types ----------

// ---------- Patient cases ----------

export type Specialty = { key: string; name_de: string; name_en: string };
export type SpecialtyWithCount = Specialty & { case_count: number };
export type CommunicationTaskInfo = { key: string; name_de: string; name_en: string; framework: string };
export type Proficiency = "native" | "fluent" | "basic" | "poor";
export type SpokenLanguage = { code: string; proficiency: Proficiency };

/** Case card: never facts or the solution. */
export type CaseSummary = {
  id: string;
  title: string;
  /** Language of the chart and the patient's story. */
  language: "de" | "en";
  specialty: Specialty;
  /** Primary task first. */
  tasks: CommunicationTaskInfo[];
  difficulty: 1 | 2 | 3;
  summary: string;
  patient_name: string;
  patient_age: number;
  patient_sex: "female" | "male" | "diverse";
  languages: SpokenLanguage[];
  status: "published" | "draft";
  verified: boolean;
};

export type ChartItem = {
  id: string;
  kind: "note" | "history" | "medication" | "lab" | "ecg" | "imaging" | "letter" | "vitals";
  title: string;
  content: string;
  /** Custom folder in the patient file; null = the standard folder for its kind. */
  folder?: string | null;
};

/** What the student sees before the call. */
export type VisitInfo = {
  /** new: first visit, only the slip; returning: earlier records exist. */
  type: "new" | "returning";
  /** What the patient told reception, in their words. */
  reason: string;
  booked_as: string;
};

export type CaseRecord = {
  id: string;
  when: string;
  kind: ChartItem["kind"];
  title: string;
  content: string;
  folder?: string | null;
  /** Results of this visit: in the file only after the call. */
  after_call?: boolean;
  /** Read link to the scanned document, if there is one. */
  scan_url: string | null;
  /** Source and licence of the scan image. */
  scan_credit?: string | null;
  /** All files of the record: the PDF report and every image. */
  files?: RecordFile[];
};

export type RecordFile = { url: string; title: string; content_type: string; credit?: string | null };

export type MediaKind = "scan" | "finding_image" | "finding_sound";
export type CaseMedia = {
  id: string;
  kind: MediaKind;
  title: string;
  description: string | null;
  record_id: string | null;
  /** Examination media: when the patient shows it in the call. */
  trigger: string | null;
  content_type: string;
  size: number;
  source: "seed" | "admin";
  url: string;
};

export type CaseChart = CaseSummary & {
  /** One line the student may show before the call. */
  hint: string | null;
  visit: VisitInfo;
  records: CaseRecord[];
  student_task: string;
  occupation: string | null;
  chart: ChartItem[];
  time_limit_minutes: number;
  /** 3D avatar in the call (web/public/avatars/<name>); null: the portrait. */
  avatar?: string | null;
};

export type ConsultationLanguage = "de" | "en";

export type PatientSessionInfo = {
  session_id: string;
  language: ConsultationLanguage;
  duration_minutes: number;
  ended: boolean;
  has_feedback: boolean;
  /** The student saved a recording of this call. */
  has_recording: boolean;
  end_reason: EndReason | null;
  started_at: string | null;
  /** The saved transcript, once the call has ended. */
  transcript: TranscriptLinePayload[];
  case: CaseChart;
};

export type SkillArea = {
  key: string;
  label: string;
  score: number;
  items: number;
  advice: string;
  /** Weak areas: a patient that practises it. */
  practise: { case_id: string; title: string } | null;
};

/** Progress over time, computed from stored feedback. */
export type Insights = {
  calls_graded: number;
  average_score: number | null;
  best_score: number | null;
  key_facts_average: number | null;
  trend: { session_id: string; case_id: string; case_title: string; started_at: string; score: number }[];
  areas: SkillArea[];
  strengths: SkillArea[];
  weaknesses: SkillArea[];
  practice_count: number;
  practice_average: number | null;
  practice_trend: { created_at: string; rating: number }[];
};

/** The student's notes for a call: free text and a checklist of things not to forget. */
export type CallNotes = { text: string; items: { text: string; done: boolean }[] };

/** A practice answer with its feedback, kept in the history. */
export type PracticeAttempt = {
  id: string;
  case_id: string;
  case_title: string | null;
  patient_name: string | null;
  situation: string | null;
  patient_says: string | null;
  answer: string;
  feedback: ScenarioFeedback;
  created_at: string;
};

export type SavedRecording = { url: string; content_type: string | null };

export type ChecklistRating = "met" | "partly" | "missed" | "not_applicable";

/** Feedback on a patient conversation, in the consultation language. */
export type CaseFeedback = {
  score: number;
  passed: boolean;
  pass_score: number;
  checklist_score: number;
  key_facts_score: number;
  summary: string;
  strengths: string[];
  improvements: { moment: string; instead: string }[];
  checklist: { id: string; text: string; weight: number; rating: ChecklistRating; evidence: string; comment: string }[];
  key_facts: { text: string; elicited: boolean; evidence: string }[];
  solution: { diagnosis: string; management: string; communication_steps: string[] };
  language: ConsultationLanguage;
};

export type MyPatientSession = {
  session_id: string;
  case_id: string;
  case_title: string;
  patient_name: string;
  language: ConsultationLanguage;
  started_at: string;
  ended: boolean;
  score: number | null;
  duration_ms: number | null;
  end_reason: EndReason | null;
  has_recording: boolean;
  /** Tutors it was shared with. */
  shares: number;
};

export type CaseProgress = { case_id: string; specialty: string; attempts: number; best_score: number | null; done: boolean };

export type Scenario = { id: string; situation: string; patient_says: string };

export type ScenarioFeedback = {
  /** 1 = harmful, 3 = okay, 5 = excellent */
  rating: 1 | 2 | 3 | 4 | 5;
  points_met: string[];
  points_missed: string[];
  pitfalls_hit: string[];
  comment: string;
  better_response: string;
};

export type CaseDraft = { id: string; title: string; source: "admin" | "web"; source_urls: string[] };
export type CaseMeta = { status: "published" | "draft"; source: string; verified: boolean; source_urls: string[] };

export type SharePurpose = "feedback" | "exam";
export type Tutor = { id: string; name: string | null; email: string | null; role: string };
export type Share = {
  id: string;
  reviewer_id: string;
  reviewer_name: string | null;
  status: "open" | "answered" | "declined" | "withdrawn";
  purpose: SharePurpose;
  rating: number | null;
  exam_score: number | null;
  feedback: string | null;
  created_at: string;
  answered_at: string | null;
};
export type ReviewItem = {
  session_id: string;
  student_name: string | null;
  case_id: string;
  case_title: string;
  patient_name: string;
  started_at: string;
  ai_score: number | null;
  request: Share;
};
export type ReviewDetail = {
  session_id: string;
  student_name: string | null;
  language: ConsultationLanguage;
  started_at: string;
  case: CaseFull;
  transcript: TranscriptLinePayload[];
  ai_feedback: CaseFeedback | null;
  request: Share;
  /** Read link to the call recording, if the student saved one. */
  recording_url: string | null;
  recording_type: string | null;
};

export type Disclosure = "volunteered" | "on_ask" | "after_trust";
export type Strictness = "lenient" | "normal" | "strict";
export type Voice = "alloy" | "ash" | "ballad" | "coral" | "echo" | "sage" | "shimmer" | "verse" | "marin" | "cedar";

export type SimulationSettings = {
  voice: Voice;
  speed: number;
  disclosure_strictness: Strictness;
  opening_line: string | null;
  time_limit_minutes: number;
  extra_prompt: string | null;
  /** 3D avatar in the call; null: the portrait. */
  avatar?: string | null;
};

export type CaseChecklistItem = { id: string; text_en: string; text_de: string; weight: 1 | 2 | 3 };

/** A whole case in seed form (what the admin editors change and save). */
export type CaseSeed = {
  id: string;
  seed_version: number;
  title: string;
  language: ConsultationLanguage;
  specialty: string;
  tasks: string[];
  difficulty: 1 | 2 | 3;
  summary: string;
  student_task: string;
  hint: string | null;
  visit: VisitInfo;
  records: {
    id: string;
    when: string;
    kind: ChartItem["kind"];
    title: string;
    content: string;
    folder?: string | null;
    after_call?: boolean;
    patient_memory?: string | null;
  }[];
  patient: PatientPersona;
  languages: SpokenLanguage[];
  chart: { kind: ChartItem["kind"]; title: string; content: string; folder?: string | null }[];
  facts: { category: string; text: string; disclosure: Disclosure }[];
  solution: {
    diagnosis: string;
    differentials: string[];
    key_facts: string[];
    management: string;
    communication_steps: string[];
  };
  checklist_extra: CaseChecklistItem[];
  simulation: SimulationSettings;
  scenarios: { id: string; situation: string; patient_says: string; good_points: string[]; pitfalls: string[] }[];
};

/** Admin view: everything, including what students never see. */
export type PatientPersona = {
  name: string;
  age: number;
  sex: "female" | "male" | "diverse";
  occupation: string | null;
  emotional_state: string;
  health_literacy: "low" | "medium" | "high";
  speech_style: string;
  background: string | null;
  speaks_for: string | null;
  /** e.g. "Turkish"; null = no accent. */
  accent: string | null;
  accent_strength: "light" | "strong";
  /** auto = follows the language level. */
  grammar_mistakes: "auto" | "none" | "some" | "many";
  filler_words: "few" | "some" | "many";
  talkativeness: "brief" | "normal" | "talkative";
  mood_shift: string | null;
};

export type CaseFull = CaseChart & {
  patient: PatientPersona;
  facts: { category: string; text: string; disclosure: Disclosure }[];
  solution: {
    diagnosis: string;
    differentials: string[];
    key_facts: string[];
    management: string;
    communication_steps: string[];
  };
  checklist: CaseChecklistItem[];
  simulation: SimulationSettings;
  source: "seed" | "admin" | "web";
};

// ---------- Accounts ----------

export type AccountRole = "student" | "tutor" | "admin";
export type AccountStatus = "invited" | "active" | "disabled" | "removed";

/** What an account may do in the admin area (practising is open to all). */
export type Permission =
  | "videos.add"
  | "videos.remove"
  | "knowledge.edit"
  | "knowledge.delete"
  | "accounts.manage"
  | "maintenance";

export type Grants = { permissions: Permission[] };

export type AppUser = Grants & {
  id: string;
  email: string | null;
  name: string | null;
  /** Admin also means every admin permission. */
  role: AccountRole;
  status: AccountStatus;
  invited_by: string | null;
  invited_at: string | null;
  last_sign_in: string | null;
  /** Signed in with a one-time password from an admin. */
  password_must_change: boolean;
};

export type ActivityEntry = {
  id: string;
  at: string;
  actor_id: string;
  /** "removed account" when the person no longer has one. */
  actor_name: string;
  /** e.g. case.publish, video.remove, account.permissions */
  action: string;
  item_kind: string;
  item_id: string;
  item_label: string | null;
  /** For edits: field -> [old, new]; for permissions: before/after. */
  changes: Record<string, unknown> | null;
};

/** Shown once to the admin, who hands it over. */
export type OneTimePassword = { user: AppUser; password: string };

// ---------- Calls ----------

/** Keep conversations 30 or 90 days, or null = until deleted. */
export type RetentionDays = 30 | 90 | null;

export type AppNotification = {
  id: string;
  kind: "asked" | "answered" | "declined";
  session_id: string;
  /** Who shared or reviewed; null = removed account. */
  actor_name: string | null;
  case_title: string | null;
  /** Stars of the review, for "answered". */
  rating: number | null;
  /** Exam score of the review, for "answered" exams. */
  exam_score: number | null;
  created_at: string;
  read: boolean;
};

/** patient_left: the patient walked out because of inappropriate behaviour. */
export type EndReason = "completed" | "user_left" | "connection_lost" | "patient_left";

export type TranscriptLinePayload = {
  id: string;
  role: "user" | "assistant";
  text: string;
  interrupted: boolean;
  started_at_ms: number | null;
  ended_at_ms: number | null;
};

export type CallEndRequest = {
  end_reason: EndReason;
  duration_ms: number;
  transcript: TranscriptLinePayload[];
};

export type CallEndResponse = {
  session_id: string;
  ended_at: string;
  end_reason: EndReason;
  already_ended: boolean;
};

export type TranscriptionTokenResponse = {
  client_secret: string;
  expires_at: string;
  webrtc_url: string;
};

export type RealtimeTokenResponse = {
  client_secret: string;
  expires_at: string;
  webrtc_url: string;
  deployment: string;
  voice: string;
  /** Planned length; the time-up notice is sent 1 minute before. */
  duration_minutes: number | null;
  /** Examination images and sounds, by the id the patient model uses (show_finding). */
  findings: Record<string, Finding>;
};

export type Finding = { kind: "image" | "sound"; title: string; url: string; credit?: string | null };

/** One FastAPI validation error (422). */
export type ValidationIssue = { loc: (string | number)[]; msg: string };

export class ApiError extends Error {
  constructor(
    public status: number,
    /** Parsed response body, e.g. { detail } or a 409 { detail, existing }. */
    public body: unknown,
  ) {
    super(`API ${status}: ${ApiError.describe(body)}`);
  }

  /** Field-level issues for 422 responses, empty otherwise. */
  get issues(): ValidationIssue[] {
    const detail = (this.body as { detail?: unknown })?.detail;
    return this.status === 422 && Array.isArray(detail)
      ? (detail as ValidationIssue[])
      : [];
  }

  private static describe(body: unknown): string {
    const detail = (body as { detail?: unknown })?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return (detail as ValidationIssue[])
        .map((d) => `${d.loc.at(-1)}: ${d.msg}`)
        .join("; ");
    }
    return "Request failed";
  }
}

/** fetch() to the API; the httpOnly session cookie signs the request. */
export async function apiFetch(path: string, init?: RequestInit): Promise<Response> {
  // FormData sets its own multipart Content-Type (with boundary); never override it.
  const isForm = init?.body instanceof FormData;
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    credentials: "include",
    headers: {
      ...(isForm || !init?.body ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers ?? {}),
    },
  });
  return response;
}

/** Changes with no body back (204) or one the caller ignores; errors as ApiError. */
async function change(path: string, method: "POST" | "PATCH" | "DELETE", body?: unknown): Promise<void> {
  const response = await apiFetch(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });
  if (!response.ok) {
    throw new ApiError(response.status, await response.json().catch(() => ({ detail: response.statusText })));
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(path, init);
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: response.statusText }));
    throw new ApiError(response.status, body);
  }
  return response.json() as Promise<T>;
}

// ---------- Endpoints ----------

export type CleanupRun = {
  id: string;
  /** job = nightly job, api = inside the running API */
  source: "job" | "api";
  started_at: string;
  duration_ms: number;
  status: "ok" | "failed";
  expired_sessions: number;
  deleted_recordings: number;
  orphaned_recordings: number;
  old_notifications: number;
  error: string | null;
};

export type CleanupStatus = {
  /** Newest first */
  runs: CleanupRun[];
  last_success_at: string | null;
  /** No successful run in the last 48 hours */
  overdue: boolean;
};

/** A tip video: uploaded, or a YouTube link. */
export type Video = {
  id: string;
  title: string;
  description: string | null;
  source: "upload" | "youtube";
  youtube_id: string | null;
  /** Shown in Start here on the home page. */
  featured: boolean;
  duration_s: number;
  width: number;
  height: number;
  /** Read-only link, the same within the hour, so the browser caches it. */
  poster_url: string;
};
export type AdminVideo = Video & { size_bytes: number; uploaded_by: string | null; created_at: string | null };
export type UploadTarget = { url: string; headers: Record<string, string> };
export type NewVideo = {
  title: string;
  description?: string | null;
  duration_s: number;
  width: number;
  height: number;
  size_bytes: number;
  content_type: "video/mp4";
  poster_type: "image/jpeg" | "image/png";
  /** The people in the video agreed to it being shared. */
  consent: true;
};

export type GraphNodeOut = { id: string; kind: string; label: string; detail: string | null; case_id: string | null };
export type CaseGraphOut = { nodes: GraphNodeOut[]; edges: { source: string; target: string; label: string }[] };

export type AiKeyStatus = {
  /** manage = set in the app; env = api/.env; null = no key. */
  source: "manage" | "env" | null;
  /** First and last characters only, e.g. "sk-…abcd". */
  hint: string | null;
  set_at: string | null;
  set_by: string | null;
};

export const api = {
  /** The signed-in account (name, role); also proves the API accepts the sign-in. */
  me: () => request<AppUser>("/me"),
  caseSpecialties: () => request<SpecialtyWithCount[]>("/cases/specialties"),
  caseTasks: () => request<CommunicationTaskInfo[]>("/cases/tasks"),
  listCases: (filters: { specialty?: string; task?: string }) => {
    const qs = new URLSearchParams(Object.entries(filters).filter(([, v]) => v) as [string, string][]);
    return request<CaseSummary[]>(`/cases?${qs}`);
  },
  randomCase: (filters: { specialty?: string; task?: string }) => {
    const qs = new URLSearchParams(Object.entries(filters).filter(([, v]) => v) as [string, string][]);
    return request<{ id: string }>(`/cases/random?${qs}`);
  },
  caseChart: (id: string) => request<CaseChart>(`/cases/${encodeURIComponent(id)}`),
  caseScenarios: (id: string) => request<Scenario[]>(`/cases/${encodeURIComponent(id)}/scenarios`),
  scenarioFeedback: (caseId: string, scenarioId: string, answer: string) =>
    request<ScenarioFeedback>(
      `/cases/${encodeURIComponent(caseId)}/scenarios/${encodeURIComponent(scenarioId)}/feedback`,
      { method: "POST", body: JSON.stringify({ answer }) },
    ),
  startPatientSession: (case_id: string, language: ConsultationLanguage) =>
    request<{ session_id: string; started_at: string }>("/patient-sessions", {
      method: "POST",
      body: JSON.stringify({ case_id, language }),
    }),
  patientSession: (id: string) => request<PatientSessionInfo>(`/patient-sessions/${encodeURIComponent(id)}`),
  /** 3D avatar: mood, gesture and face for what the patient is saying now. */
  bodyLanguage: (id: string, body: { doctor: string; patient: string }) =>
    request<Omit<Expression, "at">>(`/patient-sessions/${encodeURIComponent(id)}/body-language`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  callNotes: (id: string) => request<CallNotes & { from_previous: boolean }>(`/patient-sessions/${encodeURIComponent(id)}/notes`),
  saveCallNotes: (id: string, notes: CallNotes) =>
    request<CallNotes>(`/patient-sessions/${encodeURIComponent(id)}/notes`, { method: "PUT", body: JSON.stringify(notes) }),
  insights: () => request<Insights>("/patient-sessions/insights"),
  deletePatientSession: (id: string) => change(`/patient-sessions/${encodeURIComponent(id)}`, "DELETE"),
  practiceAttempts: () => request<PracticeAttempt[]>("/practice-attempts"),
  deletePracticeAttempt: (id: string) => change(`/practice-attempts/${encodeURIComponent(id)}`, "DELETE"),
  myPatientSessions: () => request<MyPatientSession[]>("/patient-sessions"),
  caseProgress: () => request<CaseProgress[]>("/patient-sessions/progress"),
  caseFeedback: (id: string) => request<CaseFeedback>(`/patient-sessions/${encodeURIComponent(id)}/feedback`),
  createCaseFeedback: (id: string) =>
    request<CaseFeedback>(`/patient-sessions/${encodeURIComponent(id)}/feedback`, { method: "POST" }),
  /** Save the transcript when a call ends (keepalive: also while the tab closes). */
  endPatientCall: (sessionId: string, body: CallEndRequest, opts: { keepalive?: boolean } = {}) =>
    request<CallEndResponse>(`/patient-sessions/${encodeURIComponent(sessionId)}/end`, {
      method: "POST",
      body: JSON.stringify(body),
      keepalive: opts.keepalive,
    }),
  /** Opt-in: a write link for this call's recording (only after the student clicks Save). */
  recordingUploadUrl: (sessionId: string, size: number, content_type: string) =>
    request<{ upload_url: string; headers: Record<string, string> }>(
      `/patient-sessions/${encodeURIComponent(sessionId)}/recording/upload-url`,
      { method: "POST", body: JSON.stringify({ size, content_type }) },
    ),
  completeRecording: (sessionId: string) =>
    change(`/patient-sessions/${encodeURIComponent(sessionId)}/recording/complete`, "POST"),
  savedRecording: (sessionId: string) =>
    request<SavedRecording>(`/patient-sessions/${encodeURIComponent(sessionId)}/recording`),
  patientRealtimeToken: (id: string) =>
    request<RealtimeTokenResponse>(`/patient-sessions/${encodeURIComponent(id)}/realtime-token`, { method: "POST" }),
  caseDraftFromText: (body: { text: string; language: ConsultationLanguage; specialty?: string; task?: string }) =>
    request<CaseDraft>("/case-drafts/from-text", { method: "POST", body: JSON.stringify(body) }),
  caseDraftFromWeb: (body: { topic: string; language: ConsultationLanguage; specialty?: string; task?: string }) =>
    request<CaseDraft>("/case-drafts/from-web", { method: "POST", body: JSON.stringify(body) }),
  caseDraftFromFile: (file: File, fields: { language: ConsultationLanguage; specialty?: string; task?: string }) => {
    const form = new FormData();
    form.append("file", file);
    Object.entries(fields).forEach(([k, v]) => v && form.append(k, v));
    return request<CaseDraft>("/case-drafts/from-file", { method: "POST", body: form });
  },
  adminCaseMeta: (id: string) => request<CaseMeta>(`/admin/cases/${encodeURIComponent(id)}/meta`),
  adminCaseSeed: (id: string) => request<CaseSeed>(`/admin/cases/${encodeURIComponent(id)}/seed`),
  putCaseSeed: (id: string, seed: unknown) =>
    request<CaseFull>(`/admin/cases/${encodeURIComponent(id)}/seed`, { method: "PUT", body: JSON.stringify(seed) }),
  deleteCase: (id: string) => change(`/admin/cases/${encodeURIComponent(id)}`, "DELETE"),
  caseMedia: (caseId: string) => request<CaseMedia[]>(`/admin/cases/${encodeURIComponent(caseId)}/media`),
  addCaseMedia: (caseId: string, file: File, fields: { kind: MediaKind; title: string; description?: string; record_id?: string; trigger?: string }) => {
    const form = new FormData();
    form.append("file", file);
    Object.entries(fields).forEach(([k, v]) => v && form.append(k, v));
    return request<CaseMedia>(`/admin/cases/${encodeURIComponent(caseId)}/media`, { method: "POST", body: form });
  },
  editCaseMedia: (caseId: string, mediaId: string, changes: { title?: string; description?: string | null; record_id?: string | null; trigger?: string | null }) =>
    request<CaseMedia>(`/admin/cases/${encodeURIComponent(caseId)}/media/${encodeURIComponent(mediaId)}`, {
      method: "PATCH",
      body: JSON.stringify(changes),
    }),
  replaceCaseMediaFile: (caseId: string, mediaId: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<CaseMedia>(`/admin/cases/${encodeURIComponent(caseId)}/media/${encodeURIComponent(mediaId)}/file`, {
      method: "PUT",
      body: form,
    });
  },
  deleteCaseMedia: (caseId: string, mediaId: string) =>
    change(`/admin/cases/${encodeURIComponent(caseId)}/media/${encodeURIComponent(mediaId)}`, "DELETE"),
  tutors: (q: string) => request<Tutor[]>(`/tutors?q=${encodeURIComponent(q)}`),
  shares: (sessionId: string) => request<Share[]>(`/patient-sessions/${encodeURIComponent(sessionId)}/shares`),
  share: (sessionId: string, reviewer_id: string, purpose: SharePurpose) =>
    request<Share>(`/patient-sessions/${encodeURIComponent(sessionId)}/shares`, {
      method: "POST",
      body: JSON.stringify({ reviewer_id, purpose }),
    }),
  withdrawShare: (sessionId: string, requestId: string) =>
    change(`/patient-sessions/${encodeURIComponent(sessionId)}/shares/${encodeURIComponent(requestId)}`, "DELETE"),
  reviews: () => request<ReviewItem[]>("/reviews"),
  review: (sessionId: string) => request<ReviewDetail>(`/reviews/${encodeURIComponent(sessionId)}`),
  answerReview: (sessionId: string, body: { feedback: string; rating?: number; exam_score?: number }) =>
    request<Share>(`/reviews/${encodeURIComponent(sessionId)}`, { method: "PUT", body: JSON.stringify(body) }),
  declineReview: (sessionId: string) => change(`/reviews/${encodeURIComponent(sessionId)}/decline`, "POST"),
  adminCases: () => request<CaseSummary[]>("/admin/cases"),
  adminCase: (id: string) => request<CaseFull>(`/admin/cases/${encodeURIComponent(id)}`),
  adminCasePrompt: (id: string, language: ConsultationLanguage) =>
    request<{ language: string; prompt: string }>(`/admin/cases/${encodeURIComponent(id)}/prompt?language=${language}`),
  setCasePersona: (id: string, persona: PatientPersona) =>
    request<CaseFull>(`/admin/cases/${encodeURIComponent(id)}/persona`, { method: "PUT", body: JSON.stringify(persona) }),
  setCaseSimulation: (id: string, settings: SimulationSettings) =>
    request<CaseFull>(`/admin/cases/${encodeURIComponent(id)}/simulation`, {
      method: "PUT",
      body: JSON.stringify(settings),
    }),
  setCaseStatus: (id: string, status: "published" | "draft") =>
    request<CaseFull>(`/admin/cases/${encodeURIComponent(id)}/status`, { method: "PUT", body: JSON.stringify({ status }) }),
  register: (body: { name: string; email: string; password: string; role: "student" | "tutor" }) =>
    request<AppUser>("/auth/register", { method: "POST", body: JSON.stringify(body) }),
  login: (email: string, password: string) =>
    request<AppUser>("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  logout: () => change("/auth/logout", "POST"),
  changePassword: (current_password: string, new_password: string) =>
    change("/me/password", "POST", { current_password, new_password }),
  caseGraph: (caseId?: string) =>
    request<CaseGraphOut>(`/admin/cases/graph${caseId ? `?case_id=${encodeURIComponent(caseId)}` : ""}`),
  aiKeyStatus: () => request<AiKeyStatus>("/admin/ai-key"),
  setAiKey: (api_key: string) => request<AiKeyStatus>("/admin/ai-key", { method: "PUT", body: JSON.stringify({ api_key }) }),
  testAiKey: () => request<{ ok: boolean; message: string }>("/admin/ai-key/test", { method: "POST" }),
  removeAiKey: () => request<AiKeyStatus>("/admin/ai-key", { method: "DELETE" }),
  cleanupStatus: () => request<CleanupStatus>("/admin/maintenance/cleanup"),
  notifications: () => request<AppNotification[]>("/notifications"),
  unreadNotifications: () => request<{ unread: number }>("/notifications/unread-count"),
  markNotificationRead: (id: string) => change(`/notifications/${encodeURIComponent(id)}/read`, "POST"),
  markAllNotificationsRead: () => change("/notifications/read-all", "POST"),
  getSettings: () => request<{ retention_days: RetentionDays }>("/me/settings"),
  setRetention: (retention_days: RetentionDays) =>
    request<{ retention_days: RetentionDays }>("/me/settings", {
      method: "PATCH",
      body: JSON.stringify({ retention_days }),
    }),
  // Account management (Manage accounts only; the API answers 403 for others).
  listAccounts: () => request<AppUser[]>("/admin/users"),
  addAccount: (body: Grants & { name: string; email: string; role: AccountRole }) =>
    request<OneTimePassword>("/admin/users", { method: "POST", body: JSON.stringify(body) }),
  newOneTimePassword: (id: string) =>
    request<OneTimePassword>(`/admin/users/${encodeURIComponent(id)}/password`, { method: "POST" }),
  setRole: (id: string, role: AccountRole) =>
    request<AppUser>(`/admin/users/${encodeURIComponent(id)}/role`, { method: "PUT", body: JSON.stringify({ role }) }),
  setPermissions: (id: string, grants: Grants) =>
    request<AppUser>(`/admin/users/${encodeURIComponent(id)}/permissions`, {
      method: "PUT",
      body: JSON.stringify(grants),
    }),
  /** Admin → Activity: newest first; action is a prefix such as "video" or "case.publish". */
  activity: (filters: { actor_id?: string; action?: string; page?: number }) => {
    const qs = new URLSearchParams(
      Object.entries(filters).filter(([, v]) => v !== undefined && v !== "").map(([k, v]) => [k, String(v)]),
    );
    return request<{ items: ActivityEntry[]; total: number; page: number; page_size: number }>(`/admin/activity?${qs}`);
  },
  disableAccount: (id: string) =>
    request<AppUser>(`/admin/users/${encodeURIComponent(id)}/disable`, { method: "POST" }),
  enableAccount: (id: string) =>
    request<AppUser>(`/admin/users/${encodeURIComponent(id)}/enable`, { method: "POST" }),
  removeAccount: async (id: string) => {
    const response = await apiFetch(`/admin/users/${encodeURIComponent(id)}`, { method: "DELETE" });
    if (!response.ok) {
      throw new ApiError(response.status, await response.json().catch(() => ({ detail: response.statusText })));
    }
  },
  /** Tip videos, newest first. Previews only. */
  listVideos: () => request<Video[]>("/videos"),
  /** A link to the video itself; only asked for when someone presses Play. */
  playVideo: (id: string) => request<{ url: string }>(`/videos/${encodeURIComponent(id)}/play`, { method: "POST" }),
  adminVideos: () => request<AdminVideo[]>("/admin/videos"),
  createVideo: (body: NewVideo) =>
    request<{ id: string; video: UploadTarget; poster: UploadTarget }>("/admin/videos", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  completeVideo: (id: string) =>
    request<AdminVideo>(`/admin/videos/${encodeURIComponent(id)}/complete`, { method: "POST" }),
  replacePosterLink: (id: string, posterType: NewVideo["poster_type"]) =>
    request<{ poster_blob: string; upload: UploadTarget }>(`/admin/videos/${encodeURIComponent(id)}/poster`, {
      method: "POST",
      body: JSON.stringify({ poster_type: posterType }),
    }),
  completePoster: (id: string, posterBlob: string) =>
    request<AdminVideo>(`/admin/videos/${encodeURIComponent(id)}/poster/complete`, {
      method: "POST",
      body: JSON.stringify({ poster_blob: posterBlob }),
    }),
  addYouTubeVideo: (body: { url: string; title: string; description?: string | null }) =>
    request<AdminVideo>("/admin/videos/youtube", { method: "POST", body: JSON.stringify(body) }),
  setVideoFeatured: (id: string, featured: boolean) =>
    request<AdminVideo>(`/admin/videos/${encodeURIComponent(id)}/featured`, {
      method: "POST",
      body: JSON.stringify({ featured }),
    }),
  deleteVideo: (id: string) => change(`/admin/videos/${encodeURIComponent(id)}`, "DELETE"),
  /** Token for speech-to-text-only dictation in Practice. */
  /** Speech-to-text-only token for dictation; caseId gives the transcriber context. */
  transcriptionToken: (caseId: string | null = null) =>
    request<TranscriptionTokenResponse>("/practice/transcription-token", {
      method: "POST",
      body: JSON.stringify({ case_id: caseId }),
    }),
};
