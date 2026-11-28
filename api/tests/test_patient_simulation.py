"""Patient prompt and patient calls: no solution in the prompt, disclosure rules, languages, token."""
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.graph.seed.cases_loader import load_cases, load_tasks
from app.main import app
from app.routers import patient_session as router
from app.schemas.patient_case import CaseChart, CaseFull, ChartItemOut, RecordOut, Specialty, TaskOut
from app.schemas.user import UserOut
from app.services.patient_prompt import build_patient_prompt

STUDENT = UserOut(id="stud-1", email="s@x.com", name="S", role="student", status="active")


def full_case(case_id: str) -> CaseFull:
    """A seed case as the repository would return it."""
    seed = next(c for c in load_cases() if c.id == case_id)
    tasks = {t.key: t for t in load_tasks()}
    return CaseFull(
        id=seed.id, title=seed.title, language=seed.language,
        specialty=Specialty(key=seed.specialty, name_de="X", name_en="X"),
        tasks=[TaskOut(key=k, name_de=tasks[k].name_de, name_en=tasks[k].name_en, framework=tasks[k].framework)
               for k in seed.tasks],
        difficulty=seed.difficulty, summary=seed.summary, patient_name=seed.patient.name,
        patient_age=seed.patient.age, patient_sex=seed.patient.sex, languages=seed.languages,
        status="published", verified=True, student_task=seed.student_task, occupation=seed.patient.occupation,
        chart=[ChartItemOut(id=f"c{i}", **e.model_dump()) for i, e in enumerate(seed.chart)],
        records=[RecordOut(**r.model_dump(exclude={"scan", "scan_credit", "attachments"})) for r in seed.records],
        time_limit_minutes=seed.simulation.time_limit_minutes, patient=seed.patient, facts=seed.facts,
        solution=seed.solution,
        checklist=[*[i for k in seed.tasks for i in tasks[k].checklist], *seed.checklist_extra],
        simulation=seed.simulation, source="seed",
    )


@pytest.mark.parametrize("case_id", [c.id for c in load_cases()])
def test_prompt_never_contains_the_solution(case_id):
    case = full_case(case_id)
    prompt = build_patient_prompt(case, session_language=case.language)
    assert case.solution.diagnosis not in prompt
    assert case.solution.management[:60] not in prompt
    for differential in case.solution.differentials:
        assert differential not in prompt
    # Every fact is there, each with its disclosure marker.
    for fact in case.facts:
        assert fact.text in prompt
    assert "[when asked]" in prompt and case.patient.name in prompt


def test_disclosure_markers_follow_the_rules():
    case = full_case("weber-depression")
    prompt = build_patient_prompt(case, session_language="de")
    suicidal = next(f.text for f in case.facts if f.disclosure == "after_trust")
    assert f"[after trust] {suicidal}" in prompt
    assert "Be reserved" in prompt  # strict case


def test_language_proficiency_shapes_the_prompt():
    demir = full_case("demir-pseudokrupp")
    en = build_patient_prompt(demir, session_language="en")
    assert "Your English is basic" in en and "Turkish" in en
    de = build_patient_prompt(demir, session_language="de")
    assert "You speak very little German" in de
    carter = full_case("carter-thunderclap-headache")
    assert "You speak very little German" in build_patient_prompt(carter, session_language="de")
    assert "You speak English natively" in build_patient_prompt(carter, session_language="en")


def test_opening_line_and_extra_prompt():
    case = full_case("berger-brustenge")
    case.simulation.extra_prompt = "Cough twice during the call."
    prompt = build_patient_prompt(case, session_language="de")
    assert case.simulation.opening_line in prompt and "Cough twice during the call." in prompt


@pytest.fixture
def client(monkeypatch):
    case = full_case("carter-thunderclap-headache")
    state = {"ended": False, "minted": None}

    async def get_chart(_s, case_id, include_drafts=False, include_after_call=False):
        return CaseChart(**case.model_dump(include=set(CaseChart.model_fields))) if case_id == case.id else None

    async def get_full(_s, case_id):
        return case if case_id == case.id else None

    async def create(_s, *, user_id, case_id, language, duration_minutes, retention_days):
        state["created"] = (user_id, case_id, language, duration_minutes)
        return "sess-1", datetime.now(timezone.utc)

    async def get(_s, *, session_id, user_id):
        if session_id != "sess-1" or user_id != STUDENT.id:
            return None
        return {"id": "sess-1", "case_id": case.id, "language": "de", "duration_minutes": 10,
                "started_at": datetime.now(timezone.utc), "ended": state["ended"], "transcript_json": None,
                "feedback_json": None}

    async def mint(_settings, payload):
        state["minted"] = payload
        return "ephemeral", datetime(2030, 1, 1, tzinfo=timezone.utc)

    monkeypatch.setattr(router.case_repo, "get_chart", get_chart)
    monkeypatch.setattr(router.case_repo, "get_full", get_full)

    async def list_media(_s, case_id):
        from app.schemas.patient_case import CaseMediaOut
        return [
            CaseMediaOut(id="m-scan", kind="scan", title="Letter", record_id="r1", content_type="image/png", size=1,
                         source="seed", url=f"{case_id}/m-scan.png"),
            CaseMediaOut(id="m-eyes", kind="finding_image", title="Eyes", trigger="the doctor asks to see her eyes",
                         content_type="image/png", size=1, source="admin", url=f"{case_id}/m-eyes.png"),
        ]

    monkeypatch.setattr(router.case_repo, "list_media", list_media)
    monkeypatch.setattr(router.repo, "create", create)
    monkeypatch.setattr(router.repo, "get", get)
    monkeypatch.setattr(router, "mint_client_secret", mint)
    app.dependency_overrides[get_neo4j_session] = lambda: None
    app.dependency_overrides[current_user] = lambda: STUDENT
    yield TestClient(app), state, case
    app.dependency_overrides.clear()


def test_start_info_and_token(client):
    c, state, case = client
    r = c.post("/patient-sessions", json={"case_id": case.id})
    assert r.status_code == 201 and state["created"] == (STUDENT.id, case.id, "en", 10)  # case language by default
    assert c.post("/patient-sessions", json={"case_id": "nope"}).status_code == 404
    info = c.get("/patient-sessions/sess-1").json()
    assert info["case"]["id"] == case.id and "solution" not in info["case"] and "facts" not in info["case"]
    token = c.post("/patient-sessions/sess-1/realtime-token").json()
    assert token["client_secret"] == "ephemeral" and token["voice"] == case.simulation.voice
    session = state["minted"]["session"]
    assert [t["name"] for t in session["tools"]] == ["show_finding", "end_consultation"]
    assert case.solution.diagnosis not in session["instructions"]
    assert "- f1 (picture): Eyes. Show it when: the doctor asks to see her eyes" in session["instructions"]
    assert "Letter" not in session["instructions"]  # scans are records, not findings
    assert list(token["findings"]) == ["f1"] and "/files/case-media/" in token["findings"]["f1"]["url"]
    assert "You speak very little German" in session["instructions"]  # the session is in German
    assert c.get("/patient-sessions/other").status_code == 404


def test_no_token_after_the_call_ended(client):
    c, state, _ = client
    state["ended"] = True
    assert c.post("/patient-sessions/sess-1/realtime-token").status_code == 409


def test_end_saves_the_transcript_for_the_owner_only(client, monkeypatch):
    c, _, _ = client
    saved = {}

    async def end(_s, *, session_id, user_id, body):
        if session_id != "sess-1" or user_id != STUDENT.id:
            return None
        first = "body" not in saved
        saved.setdefault("body", body)
        return {"ended_at": datetime.now(timezone.utc), "end_reason": saved["body"].end_reason,
                "already_ended": not first}

    monkeypatch.setattr(router.repo, "end", end)
    body = {"end_reason": "user_left", "duration_ms": 61_000,
            "transcript": [{"id": "i1", "role": "user", "text": "Guten Tag, was führt Sie zu mir?"}]}
    first = c.post("/patient-sessions/sess-1/end", json=body).json()
    assert first["already_ended"] is False and saved["body"].transcript[0].text.startswith("Guten Tag")
    assert c.post("/patient-sessions/sess-1/end", json=body).json()["already_ended"] is True
    assert c.post("/patient-sessions/other/end", json=body).status_code == 404
    assert c.post("/patient-sessions/sess-1/end", json={**body, "extra": 1}).status_code == 422


def test_recording_is_opt_in_checked_and_owner_only(client, monkeypatch):
    c, state, case = client
    sid = "0b7f4c1e-2a4d-4c8e-9f00-1234567890ab"  # real call ids are UUIDs

    async def get(_s, *, session_id, user_id):
        if session_id != sid or user_id != STUDENT.id:
            return None
        return {"id": sid, "case_id": case.id, "language": "en", "duration_minutes": 10,
                "started_at": datetime.now(timezone.utc), "ended": state["ended"], "transcript_json": None,
                "feedback_json": None, "recording_name": state.get("recording"), "recording_type": "video/mp4"}

    monkeypatch.setattr(router.repo, "get", get)
    url = f"/patient-sessions/{sid}/recording"
    body = {"size": 1000, "content_type": "video/mp4;codecs=avc1"}
    assert c.post(f"{url}/upload-url", json=body).status_code == 404  # call not ended yet
    state["ended"] = True
    r = c.post(f"{url}/upload-url", json=body).json()
    assert f"/files/recordings/{STUDENT.id}/{sid}" in r["upload_url"] and "mode=w" in r["upload_url"]
    assert c.post(f"{url}/upload-url", json={**body, "content_type": "text/html"}).status_code == 415
    assert c.post(f"{url}/upload-url", json={**body, "size": 600 * 1024 * 1024}).status_code == 413
    assert c.post("/patient-sessions/0b7f4c1e-2a4d-4c8e-9f00-000000000000/recording/upload-url", json=body).status_code == 404

    saved = {}

    async def verify(name):
        from app.services.recordings import StoredRecording
        return StoredRecording(size=1000, content_type="video/mp4")

    async def set_recording(_s, **kw):
        saved.update(kw)
        state["recording"] = kw["name"]
        return True

    monkeypatch.setattr(router.recordings, "verify", verify)
    monkeypatch.setattr(router.repo, "set_recording", set_recording)
    assert c.get(url).status_code == 404  # nothing saved yet
    assert c.post(f"{url}/complete").status_code == 204
    assert saved["name"] == f"{STUDENT.id}/{sid}" and saved["content_type"] == "video/mp4"
    play = c.get(url).json()
    assert "mode=r" in play["url"] and play["content_type"] == "video/mp4"
    assert c.get(f"/patient-sessions/{sid}").json()["has_recording"] is True


def test_without_findings_only_leaving_is_a_tool():
    from app.services.patient_prompt import patient_tools
    assert [t["name"] for t in patient_tools([])] == ["end_consultation"]
    prompt = build_patient_prompt(full_case("lang-befund-mammakarzinom"), session_language="en")
    assert "You have nothing to show" in prompt and "done in person" in prompt and "end_consultation" in prompt


def test_how_the_patient_sounds():
    case = full_case("demir-pseudokrupp")
    prompt = build_patient_prompt(case, session_language="en")
    assert "strong Turkish accent" in prompt and "mispronounce" in prompt
    assert "calms down when the doctor speaks slowly" in prompt
    weber = build_patient_prompt(full_case("weber-depression"), session_language="en")
    assert "answer briefly" in weber and "many filler words" in weber and "accent" not in weber.split("# Language")[0]
    case.patient.grammar_mistakes = "none"
    assert "Your grammar is correct" in build_patient_prompt(case, session_language="en")


def test_admin_sets_the_persona(monkeypatch, no_database_for_admin_checks):
    from app.routers import cases_admin
    case = full_case("weber-depression")
    stored = {"p": case.patient}

    async def get_full(_s, case_id):
        return case.model_copy(update={"patient": stored["p"]}) if case_id == case.id else None

    async def set_persona(_s, case_id, p):
        stored["p"] = p
        return True

    monkeypatch.setattr(cases_admin.repo, "get_full", get_full)
    monkeypatch.setattr(cases_admin.repo, "set_persona", set_persona)
    app.dependency_overrides[get_neo4j_session] = lambda: None
    app.dependency_overrides[current_user] = lambda: UserOut(id="a", email="a@x.com", name="A", role="admin", status="active")
    try:
        c = TestClient(app)
        body = {**case.patient.model_dump(), "accent": "Bavarian", "accent_strength": "strong", "talkativeness": "talkative"}
        r = c.put(f"/admin/cases/{case.id}/persona", json=body)
        assert r.status_code == 200 and r.json()["patient"]["accent"] == "Bavarian"
        [entry] = no_database_for_admin_checks
        assert entry["action"] == "case.persona" and entry["changes"]["accent"] == [None, "Bavarian"]
        assert c.put(f"/admin/cases/{case.id}/persona", json={**body, "talkativeness": "endless"}).status_code == 422
        app.dependency_overrides[current_user] = lambda: STUDENT
        assert c.put(f"/admin/cases/{case.id}/persona", json=body).status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_owner_deletes_a_call_with_its_recording(client, monkeypatch):
    c, _, _ = client
    removed = []

    async def delete_mine(_s, *, session_id, user_id):
        return (True, f"{user_id}/{session_id}") if session_id == "sess-1" and user_id == STUDENT.id else (False, None)

    async def delete_recording(name):
        removed.append(name)

    monkeypatch.setattr(router.repo, "delete_mine", delete_mine)
    monkeypatch.setattr(router.recordings, "delete", delete_recording)
    assert c.delete("/patient-sessions/sess-1").status_code == 204 and removed == [f"{STUDENT.id}/sess-1"]
    assert c.delete("/patient-sessions/other").status_code == 404


def test_notes_saved_and_carried_over(client, monkeypatch):
    c, _, _ = client
    store = {"notes": None, "previous": '{"text": "", "items": [{"text": "Ask about smoking", "done": true}, {"text": "Ask about the father", "done": false}]}'}

    async def get_notes(_s, *, session_id, user_id):
        if session_id != "sess-1" or user_id != STUDENT.id:
            return False, None, None
        return True, store["notes"], store["previous"]

    async def set_notes(_s, *, session_id, user_id, notes_json):
        if session_id != "sess-1":
            return False
        store["notes"] = notes_json
        return True

    monkeypatch.setattr(router.repo, "get_notes", get_notes)
    monkeypatch.setattr(router.repo, "set_notes", set_notes)
    carried = c.get("/patient-sessions/sess-1/notes").json()
    assert carried["from_previous"] and [i["text"] for i in carried["items"]] == ["Ask about the father"]
    body = {"text": "Wife pushed him to come.", "items": [{"text": "Ask about the father", "done": True}]}
    assert c.put("/patient-sessions/sess-1/notes", json=body).status_code == 200
    saved = c.get("/patient-sessions/sess-1/notes").json()
    assert saved["text"] == "Wife pushed him to come." and saved["items"][0]["done"] and not saved["from_previous"]
    assert c.put("/patient-sessions/sess-1/notes", json={"items": [{"text": ""}]}).status_code == 422
    assert c.get("/patient-sessions/other/notes").status_code == 404


def test_insights_from_stored_feedback(client, monkeypatch):
    import json as _json
    c, _, _ = client
    now = datetime.now(timezone.utc)

    def fb(ratings, facts):
        return _json.dumps({"checklist": [{"id": i, "rating": r, "weight": 2} for i, r in ratings.items()],
                            "key_facts_score": facts})

    async def graded(_s, user_id):
        return [
            {"session_id": "a", "case_id": "x", "case_title": "X", "started_at": now, "score": 40,
             "feedback_json": fb({"greet": "met", "open-start": "met", "empathy": "missed", "ice": "missed",
                                  "summary": "missed", "teach-back": "partly"}, 30)},
            {"session_id": "b", "case_id": "y", "case_title": "Y", "started_at": now, "score": 60,
             "feedback_json": fb({"greet": "met", "open-start": "met", "empathy": "partly", "ice": "missed"}, 50)},
        ]

    async def open_case(_s, user_id, tasks):
        return {"case_id": "weber-depression", "title": "Can't sleep any more"} if "difficult-emotions" in tasks else None

    async def attempts(_s, user_id):
        return [{"created_at": now, "feedback": {"rating": 3}}, {"created_at": now, "feedback": {"rating": 5}}]

    monkeypatch.setattr(router.repo, "graded", graded)
    monkeypatch.setattr(router.repo, "open_case_for_tasks", open_case)
    monkeypatch.setattr(router.practice_attempt, "list_mine", attempts)
    r = c.get("/patient-sessions/insights").json()
    assert (r["calls_graded"], r["average_score"], r["best_score"], r["key_facts_average"]) == (2, 50, 60, 40)
    assert [s["key"] for s in r["strengths"]] == ["opening"]
    weak = {w["key"]: w for w in r["weaknesses"]}
    assert "empathy" in weak and weak["empathy"]["practise"]["case_id"] == "weber-depression"
    assert r["practice_count"] == 2 and r["practice_average"] == 4.0


def test_patient_knows_the_past_but_not_todays_results():
    case = full_case("okafor-epilepsy-medication")
    case.records.append(RecordOut(id="today-ct", when="today", kind="imaging", title="CT today", content="SECRET RESULT",
                                  after_call=True))
    prompt = build_patient_prompt(case, session_language="en")
    past = prompt[prompt.index("# Your medical past"):]
    assert "5 months ago: Emergency department letter, first seizure" in past and "Tongue bitten" in past
    assert "SECRET RESULT" not in prompt
    assert "# Your medical past" not in build_patient_prompt(full_case("berger-brustenge"), session_language="en")



def test_parent_tells_the_childs_past():
    prompt = build_patient_prompt(full_case("demir-pseudokrupp"), session_language="en")
    assert "# Medical past of her daughter Lina (6 months)" in prompt and "U4 check-up" in prompt
    assert "patch closure" not in prompt.lower()  # results of this visit stay out

