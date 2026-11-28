"""Patient cases: seed files, what students see, and the full case (grader, admin).

The full case (facts, solution, checklist) is never sent to students: only
`CaseChart` and `CaseSummary` are.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

CaseLanguage = Literal["de", "en"]
Proficiency = Literal["native", "fluent", "basic", "poor"]
Disclosure = Literal["volunteered", "on_ask", "after_trust"]
FactCategory = Literal[
    "symptom", "history", "medication", "allergy", "family", "social", "finding", "concern", "expectation"
]
ChartKind = Literal["note", "history", "medication", "lab", "ecg", "imaging", "letter", "vitals"]
Framework = Literal["calgary", "spikes", "consent", "sdm", "medication", "emotions", "mi"]
Strictness = Literal["lenient", "normal", "strict"]
CaseStatus = Literal["published", "draft"]
CaseSource = Literal["seed", "admin", "web"]
# Voices of the OpenAI Realtime API.
Voice = Literal["alloy", "ash", "ballad", "coral", "echo", "sage", "shimmer", "verse", "marin", "cedar"]

_KEY = r"^[a-z0-9]+(-[a-z0-9]+)*$"


class Specialty(BaseModel):
    key: str = Field(..., pattern=_KEY)
    name_de: str
    name_en: str


class ChecklistItem(BaseModel):
    id: str = Field(..., pattern=_KEY)
    text_en: str = Field(..., max_length=300)
    text_de: str = Field(..., max_length=300)
    weight: int = Field(..., ge=1, le=3)


class CommunicationTask(BaseModel):
    key: str = Field(..., pattern=_KEY)
    name_de: str
    name_en: str
    framework: Framework
    description_en: str = Field(..., max_length=500)
    checklist: list[ChecklistItem] = Field(default_factory=list)


class PatientPersona(BaseModel):
    name: str = Field(..., max_length=100)
    age: int = Field(..., ge=0, le=120)
    sex: Literal["female", "male", "diverse"]
    occupation: str | None = Field(None, max_length=100)
    emotional_state: str = Field(..., max_length=300, description="e.g. worried, playing it down")
    health_literacy: Literal["low", "medium", "high"]
    speech_style: str = Field(..., max_length=300, description="How they talk: short answers, dialect, rambling")
    background: str | None = Field(None, max_length=600, description="Life situation the patient may talk about")
    speaks_for: str | None = Field(
        None, max_length=200, description="Set when the speaker is a relative, e.g. 'son Emir (3 years)'"
    )
    # How they sound (all optional; the defaults leave it to the language level and speech style).
    accent: str | None = Field(None, max_length=60, description="e.g. 'Turkish', 'Scottish'; none = no accent")
    accent_strength: Literal["light", "strong"] = "light"
    grammar_mistakes: Literal["auto", "none", "some", "many"] = Field(
        "auto", description="auto = follows the language level"
    )
    filler_words: Literal["few", "some", "many"] = "some"
    talkativeness: Literal["brief", "normal", "talkative"] = "normal"
    mood_shift: str | None = Field(
        None, max_length=300, description="How the mood changes, e.g. 'gets angry when rushed, calms down when listened to'"
    )


class SpokenLanguage(BaseModel):
    code: str = Field(..., pattern=r"^[a-z]{2}$")
    proficiency: Proficiency


FOLDER_DESCRIPTION = "Custom folder in the patient file; empty = the standard folder for its kind"


class ChartEntry(BaseModel):
    kind: ChartKind
    title: str = Field(..., max_length=150)
    content: str = Field(..., max_length=12000)
    folder: str | None = Field(None, max_length=60, description=FOLDER_DESCRIPTION)


class CaseFact(BaseModel):
    category: FactCategory
    text: str = Field(..., max_length=600)
    disclosure: Disclosure


class CaseSolution(BaseModel):
    diagnosis: str = Field(..., max_length=300)
    differentials: list[str] = Field(default_factory=list, max_length=10)
    key_facts: list[str] = Field(default_factory=list, max_length=15, description="What a good student elicits")
    management: str = Field(..., max_length=1500)
    communication_steps: list[str] = Field(default_factory=list, max_length=15)


class SimulationSettings(BaseModel):
    voice: Voice = "alloy"
    speed: float = Field(1.0, ge=0.25, le=1.5)
    disclosure_strictness: Strictness = "normal"
    opening_line: str | None = Field(None, max_length=300)
    time_limit_minutes: int = Field(12, ge=3, le=30)
    extra_prompt: str | None = Field(None, max_length=2000)
    avatar: str | None = Field(
        None, pattern=r"^[a-z0-9-]{1,60}$",
        description="3D avatar in the call (web/public/avatars/<name>/); none: the portrait is shown",
    )


class PracticeScenario(BaseModel):
    """A moment of the conversation to practise: the patient says X, how do you respond?"""

    id: str = Field(..., pattern=_KEY)
    situation: str = Field(..., max_length=400)
    patient_says: str = Field(..., max_length=600)
    good_points: list[str] = Field(..., min_length=1, max_length=6, description="What a good response does")
    pitfalls: list[str] = Field(default_factory=list, max_length=6)


class ScenarioOut(BaseModel):
    """What the student sees: never the good points or pitfalls (they come with the feedback)."""

    id: str
    situation: str
    patient_says: str


VisitType = Literal["new", "returning"]
MediaKind = Literal["scan", "finding_image", "finding_sound"]


class VisitInfo(BaseModel):
    """What the doctor knows before the patient walks in, like a real appointment slip."""

    type: VisitType = Field("new", description="new: first visit, only the slip; returning: earlier records exist")
    reason: str = Field("", max_length=300, description="What the patient told reception, in their words")
    booked_as: str = Field("", max_length=100, description="e.g. 'Emergency department', 'Follow-up', 'GP referral'")


class RecordAttachment(BaseModel):
    """Seed only: a file of a record, e.g. the PDF report or an X-ray image (in seed/media/<case id>/)."""

    file: str = Field(..., pattern=r"^[a-z0-9-]{1,80}\.(png|jpg|webp|pdf)$")
    title: str = Field(..., max_length=150)
    credit: str | None = Field(None, max_length=300, description="Source and licence, for openly licensed images")


class CaseRecord(BaseModel):
    """An earlier record of a returning patient (visit note, letter, lab, imaging report)."""

    id: str = Field(..., pattern=_KEY)
    when: str = Field(..., max_length=60, description="e.g. '6 months ago', 'March 2026'")
    kind: ChartKind
    title: str = Field(..., max_length=150)
    content: str = Field(..., max_length=12000)
    folder: str | None = Field(None, max_length=60, description=FOLDER_DESCRIPTION)
    after_call: bool = Field(False, description="Results of this visit: shown only after the conversation")
    patient_memory: str | None = Field(
        None, max_length=800, description="What the patient remembers of this visit, in plain words (for the patient prompt)"
    )
    scan: str | None = Field(
        None, pattern=r"^[a-z0-9-]{1,80}\.(png|jpg|webp)$", description="Seed only: file in seed/media/<case id>/"
    )
    scan_credit: str | None = Field(None, max_length=300, description="Seed only: source and licence of the scan image")
    attachments: list[RecordAttachment] = Field(default_factory=list, max_length=8, description="Seed only: more files")


class FindingSeed(BaseModel):
    """Something the doctor can see or hear in the call, shown when it is asked for (seed only)."""

    id: str = Field(..., pattern=_KEY)
    kind: Literal["image", "sound"]
    title: str = Field(..., max_length=150)
    trigger: str = Field(..., max_length=300, description="When the patient shows it, e.g. 'the doctor asks to see the tongue'")
    credit: str | None = Field(None, max_length=300, description="Source and licence, for openly licensed images")
    file: str = Field(..., pattern=r"^[a-z0-9-]{1,80}\.(png|jpg|webp|mp3|wav|ogg|m4a)$")


class CaseSeed(BaseModel):
    """One seed file in app/graph/seed/cases/. Raise seed_version to reload a changed seed."""

    id: str = Field(..., pattern=_KEY)
    seed_version: int = Field(1, ge=1)
    title: str = Field(..., max_length=150)
    language: CaseLanguage
    specialty: str = Field(..., pattern=_KEY)
    tasks: list[str] = Field(..., min_length=1, description="Communication task keys, primary first")
    difficulty: int = Field(2, ge=1, le=3)
    summary: str = Field(..., max_length=400, description="Shown on the case card")
    student_task: str = Field(..., max_length=800, description="What the student is asked to do (grader, tutor)")
    hint: str | None = Field(None, max_length=200, description="One line the student may show before the call")
    visit: VisitInfo = Field(default_factory=VisitInfo)
    records: list[CaseRecord] = Field(default_factory=list, max_length=40)
    findings: list[FindingSeed] = Field(default_factory=list, max_length=20)
    patient: PatientPersona
    languages: list[SpokenLanguage] = Field(..., min_length=1)
    chart: list[ChartEntry] = Field(default_factory=list)
    facts: list[CaseFact] = Field(..., min_length=3)
    solution: CaseSolution
    checklist_extra: list[ChecklistItem] = Field(default_factory=list)
    simulation: SimulationSettings = Field(default_factory=SimulationSettings)
    scenarios: list[PracticeScenario] = Field(default_factory=list)

    @model_validator(mode="after")
    def _each_language_once(self):
        codes = [lang.code for lang in self.languages]
        if len(codes) != len(set(codes)):
            raise ValueError("each language once")
        return self


# ---------- Responses ----------


class SpecialtyOut(Specialty):
    case_count: int = 0


class TaskOut(BaseModel):
    key: str
    name_de: str
    name_en: str
    framework: Framework


class CaseSummary(BaseModel):
    """Case card: no facts, no solution."""

    id: str
    title: str
    language: CaseLanguage
    specialty: Specialty
    tasks: list[TaskOut]
    difficulty: int
    summary: str
    patient_name: str
    patient_age: int
    patient_sex: str
    languages: list[SpokenLanguage]
    status: CaseStatus
    verified: bool


class ChartItemOut(ChartEntry):
    id: str


class RecordFile(BaseModel):
    url: str
    title: str
    content_type: str
    credit: str | None = None


class RecordOut(BaseModel):
    id: str
    when: str
    kind: ChartKind
    title: str
    content: str
    folder: str | None = None
    after_call: bool = False
    patient_memory: str | None = None
    scan_url: str | None = Field(None, description="Read link to the scanned document, if there is one")
    scan_credit: str | None = Field(None, description="Source and licence of the scan image")
    files: list[RecordFile] = Field(default_factory=list, description="All files of the record: PDF report, images")


class CaseChart(CaseSummary):
    """What the student sees before the call, like a real doctor: never facts or the solution."""

    student_task: str
    hint: str | None = None
    visit: VisitInfo = Field(default_factory=VisitInfo)
    occupation: str | None
    chart: list[ChartItemOut]
    records: list[RecordOut] = Field(default_factory=list)
    time_limit_minutes: int
    avatar: str | None = Field(None, description="3D avatar shown in the call instead of the portrait")


class CaseFull(CaseChart):
    """Everything: for the patient prompt (without solution), the grader and admins."""

    patient: PatientPersona
    facts: list[CaseFact]
    solution: CaseSolution
    checklist: list[ChecklistItem] = Field(..., description="Task templates plus case additions")
    simulation: SimulationSettings
    source: CaseSource


class CaseMediaOut(BaseModel):
    """A file of a case (admin view): a scan of a record, or an examination image or sound."""

    id: str
    kind: MediaKind
    title: str
    description: str | None = None
    record_id: str | None = Field(None, description="Scans: the record it belongs to")
    trigger: str | None = Field(None, description="Examination media: when the patient shows it in the call")
    content_type: str
    size: int
    source: Literal["seed", "admin"]
    url: str
