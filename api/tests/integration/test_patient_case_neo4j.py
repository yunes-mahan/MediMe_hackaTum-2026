"""Patient case queries against a local Neo4j: seeding, chart without secrets, full case, filters.

Seeds the regular seed cases (as the setup script does; existing cases are kept)
and writes one throwaway case, deleted afterwards.
"""
import uuid

from app.graph.repositories import patient_case as repo
from app.graph.seed.cases_loader import load_cases, seed_all


def test_seed_and_read(with_session):
    async def body(session):
        counts = await seed_all(session)
        assert counts["created"] + counts["updated"] + counts["kept"] == len(load_cases())

        specialties = await repo.list_specialties(session)
        assert len(specialties) == 8 and all(s.case_count >= 1 for s in specialties)
        assert len(await repo.list_tasks(session)) == 7

        notfall = await repo.list_cases(session, specialty="notfall")
        assert notfall and all(c.specialty.key == "notfall" for c in notfall)
        bbn = await repo.list_cases(session, task="breaking-bad-news")
        assert bbn and all(any(t.key == "breaking-bad-news" for t in c.tasks) for c in bbn)
        assert await repo.random_case_id(session, specialty="notfall") in {c.id for c in notfall}

        chart = await repo.get_chart(session, "demir-pseudokrupp")
        dumped = chart.model_dump_json()
        # Before the call: no solution and no results of this visit (the echo shows the heart defect).
        assert chart.chart and "patch closure" not in dumped.lower() and "furosemide" not in dumped.lower()
        assert chart.visit.type == "returning" and chart.hint and chart.records
        assert not any(r.after_call for r in chart.records)
        assert [lang.proficiency for lang in chart.languages][0] == "native"

        full = await repo.get_full(session, "demir-pseudokrupp")
        assert full.solution.diagnosis.startswith("RSV bronchiolitis") and len(full.facts) >= 5
        assert full.patient.speaks_for == "her daughter Lina (6 months)"
        keys = [i.id for i in full.checklist]
        assert "greet" in keys and "simple-language" in keys and len(keys) == len(set(keys))
        assert full.simulation.voice == "shimmer" and full.patient.name == "Aylin Demir"

    with_session(body)


def test_reseed_keeps_edits_and_force_resets(with_session):
    case = load_cases()[0].model_copy(update={"id": f"it-case-{uuid.uuid4().hex[:8]}"})

    async def body(session):
        try:
            assert await repo.upsert_case(session, case) == "created"
            await session.run("MATCH (c:PatientCase {id: $id}) SET c.title = 'Edited'", id=case.id)
            assert await repo.upsert_case(session, case) == "kept"
            assert (await repo.get_chart(session, case.id)).title == "Edited"
            assert await repo.upsert_case(session, case, force=True) == "updated"
            assert (await repo.get_chart(session, case.id)).title == case.title
            full = await repo.get_full(session, case.id)
            assert len(full.facts) == len(case.facts)  # replaced, not doubled
        finally:
            await repo.delete_case(session, case.id)

    with_session(body)


def test_feedback_marks_done_and_progress(with_session):
    from app.graph.repositories import patient_session as sessions

    user_id = f"it-user-{uuid.uuid4().hex[:8]}"

    async def body(session):
        try:
            await seed_all(session)
            await session.run("CREATE (:User {id: $id, status: 'active', role: 'student'})", id=user_id)
            first, _ = await sessions.create(session, user_id=user_id, case_id="berger-brustenge", language="de",
                                             duration_minutes=12, retention_days=30)
            second, _ = await sessions.create(session, user_id=user_id, case_id="berger-brustenge", language="de",
                                              duration_minutes=12, retention_days=30)
            assert await sessions.create(session, user_id=user_id, case_id="nope", language="de",
                                         duration_minutes=12, retention_days=30) is None
            assert await sessions.save_feedback(session, session_id=first, user_id=user_id, feedback_json='{"a":1}',
                                                score=55, pass_score=70) == '{"a":1}'
            row = next(r for r in await sessions.progress(session, user_id) if r["case_id"] == "berger-brustenge")
            assert row == {"case_id": "berger-brustenge", "specialty": "innere-medizin", "attempts": 1,
                           "best_score": 55, "done": False}
            await sessions.save_feedback(session, session_id=second, user_id=user_id, feedback_json='{"b":2}',
                                         score=82, pass_score=70)
            # Stored once: a second save keeps the first feedback.
            assert await sessions.save_feedback(session, session_id=second, user_id=user_id,
                                                feedback_json='{"c":3}', score=10, pass_score=70) == '{"b":2}'
            row = next(r for r in await sessions.progress(session, user_id) if r["case_id"] == "berger-brustenge")
            assert row["done"] and row["best_score"] == 82 and row["attempts"] == 2
            mine = await sessions.list_mine(session, user_id)
            assert [m["score"] for m in mine] == [82, 55] or [m["score"] for m in mine] == [55, 82]
        finally:
            await session.run("MATCH (s:Session {user_id: $id}) DETACH DELETE s", id=user_id)
            await session.run("MATCH (u:User {id: $id}) DETACH DELETE u", id=user_id)

    with_session(body)


def test_seed_round_trip_and_delete(with_session):
    original = next(c for c in load_cases() if c.id == "okafor-epilepsy-medication")
    case = original.model_copy(update={"id": f"it-rt-{uuid.uuid4().hex[:8]}"})

    async def body(session):
        try:
            await repo.upsert_case(session, case, force=True, status="draft", source="web", verified=False,
                                   source_urls=["https://example.org"])
            assert await repo.list_scenarios(session, case.id) == []  # drafts are not offered to students
            seed = await repo.get_seed(session, case.id)
            # Scans and findings are media (CaseMedia), not part of the exported seed.
            expected = case.model_copy(update={"records": [r.model_copy(update={"scan": None}) for r in case.records],
                                               "findings": []})
            assert seed.model_dump(exclude={"id"}) == expected.model_dump(exclude={"id"})
            meta = await repo.case_meta(session, case.id)
            assert meta["status"] == "draft" and meta["source_urls"] == ["https://example.org"]
            assert await repo.delete_case(session, case.id) == []  # no media files to delete
            assert await repo.get_full(session, case.id) is None
        finally:
            await repo.delete_case(session, case.id)

    with_session(body)


def test_records_with_scans_and_seed_media(with_session):
    """A returning patient's records come in order; seed scans are linked and signed; admin media survives a reseed."""
    async def body(session):
        await seed_all(session)
        chart = await repo.get_chart(session, "okafor-epilepsy-medication")
        assert chart.visit.type == "returning" and [r.id for r in chart.records] == ["first-seizure", "mri", "eeg"]
        scans = {r.id: r.scan_url for r in chart.records}
        assert "/files/case-media/okafor-epilepsy-medication/seed-mri.png" in scans["mri"] and scans["eeg"] is None
        media = await repo.list_media(session, "okafor-epilepsy-medication")
        assert {m.id for m in media if m.source == "seed"} == {"seed-first-seizure", "seed-mri", "seed-tongue"}

        extra = await repo.add_media(session, "okafor-epilepsy-medication", {
            "id": "it-" + uuid.uuid4().hex[:8], "kind": "finding_image", "title": "Bitten tongue",
            "file": "okafor-epilepsy-medication/it-test.png", "content_type": "image/png", "size": 10,
        })
        try:
            await seed_all(session, force_cases=True)
            after = await repo.list_media(session, "okafor-epilepsy-medication")
            assert extra.id in {m.id for m in after} and len([m for m in after if m.source == "seed"]) == 3
            seed = await repo.get_seed(session, "okafor-epilepsy-medication")
            assert [r.id for r in seed.records] == ["first-seizure", "mri", "eeg"] and seed.visit.type == "returning"
        finally:
            await repo.delete_media(session, "okafor-epilepsy-medication", extra.id)

    with_session(body)


def test_visit_results_after_call_and_patient_memory(with_session):
    """Results of this visit only after the call; what the patient remembers goes to the prompt, never to the student."""
    async def body(session):
        await seed_all(session)
        before = await repo.get_chart(session, "brandt-copd-smoker")
        after = await repo.get_chart(session, "brandt-copd-smoker", include_after_call=True)
        assert before.records and not any(r.after_call for r in before.records)
        assert any(r.after_call for r in after.records) and len(after.records) > len(before.records)
        assert all(r.patient_memory is None for r in after.records)
        full = await repo.get_full(session, "brandt-copd-smoker")
        assert any(r.patient_memory for r in full.records) and any(r.after_call for r in full.records)

    with_session(body)
