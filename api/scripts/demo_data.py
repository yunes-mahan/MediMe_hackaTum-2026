"""Demo data for a presentation: graded calls over the last week, a tutor review, a student's call to review.

    podman compose exec api python scripts/demo_data.py --email you@example.org
    podman compose exec api python scripts/demo_data.py --remove

The calls are scripted (scripts/demo_conversations.py) and graded by the real feedback model, so the
feedback is genuine; it needs the OpenAI key. Everything created is marked `demo` and --remove deletes it.
Two demo accounts are added (a tutor and a student) with random passwords nobody knows.
"""
import argparse
import asyncio
import logging
import secrets
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from neo4j import AsyncGraphDatabase  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.graph.repositories import demo  # noqa: E402
from app.graph.repositories import patient_case as cases  # noqa: E402
from app.graph.repositories import patient_session as calls  # noqa: E402
from app.graph.repositories import patient_share as shares  # noqa: E402
from app.graph.repositories import user as users  # noqa: E402
from app.schemas.call import CallEndIn, TranscriptLineIn  # noqa: E402
from app.services import case_feedback  # noqa: E402
from app.services.openai_client import get_openai_client  # noqa: E402
from app.services.passwords import hash_password  # noqa: E402
from demo_conversations import OWN_CALLS, STUDENT_CALL, TUTOR_REVIEW  # noqa: E402

TUTOR = {"email": "anna.roth@demo.local", "name": "Dr. Anna Roth", "role": "tutor"}
STUDENT = {"email": "mia.keller@demo.local", "name": "Mia Keller", "role": "student"}


async def demo_user(session, spec) -> str:
    found = await users.get_by_email(session, spec["email"])
    if found:
        return found.id
    created = await users.create(
        session, user_id=str(uuid.uuid4()), email=spec["email"], name=spec["name"], role=spec["role"],
        password_hash=hash_password(secrets.token_urlsafe(24)), password_must_change=True,
    )
    await demo.mark_user(session, created.id)
    return created.id


async def graded_call(session, user_id: str, spec: dict) -> tuple[str, int]:
    case = await cases.get_full(session, spec["case_id"])
    sid, _ = await calls.create(session, user_id=user_id, case_id=case.id, language=case.language,
                                duration_minutes=15, retention_days=None)
    lines = [TranscriptLineIn(id=f"demo-{i}", role="user" if who == "u" else "assistant", text=text)
             for i, (who, text) in enumerate(spec["lines"])]
    ms = spec["minutes"] * 60_000
    await calls.end(session, session_id=sid, user_id=user_id,
                    body=CallEndIn(end_reason="completed", duration_ms=ms, transcript=lines))
    feedback = await case_feedback.grade(get_openai_client(), case, lines, case.language)
    await calls.save_feedback(session, session_id=sid, user_id=user_id, feedback_json=feedback.model_dump_json(),
                              score=feedback.score, pass_score=case_feedback.PASS_SCORE)
    day = datetime.now(timezone.utc).replace(hour=spec["hour"], minute=0, second=0, microsecond=0)
    await demo.date_call(session, sid, (day - timedelta(days=spec["days_ago"])).isoformat(), ms)
    print(f"  {case.patient_name}: score {feedback.score}")
    return sid, feedback.score


async def main(email: str | None, remove: bool) -> None:
    settings = get_settings()
    driver = AsyncGraphDatabase.driver(settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password))
    try:
        async with driver.session(database=settings.neo4j_database) as session:
            if remove:
                print("removed:", await demo.remove(session))
                return
            me = await users.get_by_email(session, email.strip().lower())
            if me is None:
                sys.exit("No account with that email. Register first, then run this again.")
            tutor = await demo_user(session, TUTOR)
            student = await demo_user(session, STUDENT)

            print(f"Calls of {me.name}:")
            own = [await graded_call(session, me.id, spec) for spec in OWN_CALLS]
            # The tutor reviews the last (best) call.
            last_sid, _ = own[-1]
            await shares.share(session, owner=me.id, session_id=last_sid, reviewer_id=tutor, purpose="feedback")
            await shares.answer(session, me=tutor, session_id=last_sid, rating=5, exam_score=None,
                                feedback=TUTOR_REVIEW, pass_score=case_feedback.PASS_SCORE)
            print(f"  reviewed by {TUTOR['name']}")

            print(f"Call of {STUDENT['name']}, shared with {me.name} for a review:")
            sid, _ = await graded_call(session, student, STUDENT_CALL)
            await shares.share(session, owner=student, session_id=sid, reviewer_id=me.id, purpose="feedback")
            await demo.mark_shares(session)
            print("Done. Remove it again with: python scripts/demo_data.py --remove")
    finally:
        await driver.close()


if __name__ == "__main__":
    logging.getLogger("neo4j.notifications").setLevel(logging.ERROR)  # "property does not exist yet" warnings
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--email", help="Account that gets the demo calls")
    group.add_argument("--remove", action="store_true", help="Delete all demo data")
    args = parser.parse_args()
    asyncio.run(main(args.email, args.remove))
