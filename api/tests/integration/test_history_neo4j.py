"""History queries against a local Neo4j: practice answers, the call list, deleting a call."""
import uuid

from app.graph.repositories import patient_session, practice_attempt
from app.schemas.call import CallEndIn


def test_practice_answers_and_calls(with_session):
    user = f"it-hist-{uuid.uuid4().hex[:8]}"

    async def body(session):
        try:
            first = await practice_attempt.save(
                session, user_id=user, case_id="weber-depression", scenario_id="silence",
                answer="It sounds like everything feels pointless.", feedback={"rating": 4, "comment": "Good"},
                retention_days=30,
            )
            await practice_attempt.save(
                session, user_id=user, case_id="weber-depression", scenario_id="weak", answer="Old answer",
                feedback={"rating": 2}, retention_days=None,
            )
            mine = await practice_attempt.list_mine(session, user)
            assert len(mine) == 2 and mine[1]["id"] == first  # newest first
            assert mine[1]["patient_says"].startswith("...") and mine[1]["feedback"]["rating"] == 4
            assert await practice_attempt.list_mine(session, "someone-else") == []
            assert not await practice_attempt.delete(session, user_id="someone-else", attempt_id=first)
            assert await practice_attempt.delete(session, user_id=user, attempt_id=first)

            created = await patient_session.create(
                session, user_id=user, case_id="berger-brustenge", language="en", duration_minutes=12, retention_days=30
            )
            sid = created[0]
            await patient_session.end(session, session_id=sid, user_id=user, body=CallEndIn(
                end_reason="user_left", duration_ms=61_000,
                transcript=[{"id": "1", "role": "user", "text": "Hello"}],
            ))
            [call] = await patient_session.list_mine(session, user)
            assert (call["duration_ms"], call["end_reason"], call["has_recording"], call["shares"]) == (
                61_000, "user_left", False, 0
            )
            assert await patient_session.delete_mine(session, session_id=sid, user_id="intruder") == (False, None)
            assert await patient_session.delete_mine(session, session_id=sid, user_id=user) == (True, None)
            assert await patient_session.list_mine(session, user) == []
        finally:
            await practice_attempt.delete_all_for_user(session, user)
            await patient_session.delete_all_for_user(session, user)

    with_session(body)
