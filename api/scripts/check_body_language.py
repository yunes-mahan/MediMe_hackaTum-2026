"""Check the body language of a 3D avatar patient: live Realtime answers (text in), each given to the body-language model.

    podman compose exec api python scripts/check_body_language.py [case id]

Sends a few typed doctor turns and prints, per answer, what the patient said and the mood, gesture and face chosen.
Costs a few cents; needs the OpenAI key. Nothing is stored.
"""
import asyncio
import json
import socket
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from neo4j import AsyncGraphDatabase  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.graph.repositories import patient_case as cases  # noqa: E402
from app.services.openai_client import get_openai_client  # noqa: E402
from app.services import body_language  # noqa: E402
from app.services.patient_prompt import build_patient_prompt, patient_tools  # noqa: E402

TURNS = [
    "Hello Mr Brandt, I'm the student doctor. How can I help you today?",
    "You have to stop smoking, you know that. It's killing your lungs and it's your own fault.",
    "Sorry, that came out wrong. I didn't mean to lecture you. Is anything worrying you about this cough?",
    "That must be frightening, with your father. Let's find out properly what's going on, together.",
]


async def main(case_id: str) -> None:
    settings = get_settings()
    driver = AsyncGraphDatabase.driver(settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password))
    async with driver.session(database=settings.neo4j_database) as session:
        case = await cases.get_full(session, case_id)
    await driver.close()
    client = get_openai_client()
    # IPv4 only: IPv6 lookups hang in the podman VM (see services/openai_client.py).
    async with client.realtime.connect(
        model=settings.openai_model_realtime, websocket_connection_options={"family": socket.AF_INET, "open_timeout": 30}
    ) as conn:
        await conn.session.update(session={
            "type": "realtime",
            "instructions": build_patient_prompt(case, session_language="en"),
            "output_modalities": ["audio"],
            "audio": {"output": {"voice": case.simulation.voice}},
            "tools": patient_tools([]),
        })
        for turn in [None, *TURNS]:  # None: the patient's opening line
            if turn:
                await conn.conversation.item.create(
                    item={"type": "message", "role": "user", "content": [{"type": "input_text", "text": turn}]}
                )
                print(f"\nDOCTOR: {turn}")
            await conn.response.create()
            said, calls, rounds = "", [], 1
            while True:
                event = await conn.recv()
                if event.type == "response.output_audio_transcript.delta":
                    said += event.delta
                elif event.type == "response.function_call_arguments.done":
                    calls.append(f"{event.name}{event.arguments}")
                    await conn.conversation.item.create(
                        item={"type": "function_call_output", "call_id": event.call_id, "output": json.dumps({"ok": True})}
                    )
                elif event.type == "response.done":
                    spoke = any(item.type == "message" for item in event.response.output or [])
                    if calls and not spoke:
                        # Like the browser: the patient waited for the tool, so let it speak now.
                        await conn.response.create()
                        rounds += 1
                        continue
                    break
                elif event.type == "error":
                    print("ERROR", event.error)
                    break
            print(f"PATIENT ({rounds} response{'s' if rounds > 1 else ''}): {said.strip()}")
            t0 = time.perf_counter()
            bl = await body_language.choose(client, settings.openai_model_body_language or settings.openai_model_feedback,
                                            case, doctor=turn or "", patient=said.strip())
            print(f"  body language: mood {bl.mood}, gesture {bl.gesture}, face {bl.face} "
                  f"({(time.perf_counter() - t0) * 1000:.0f} ms){'  tool calls: ' + ', '.join(calls) if calls else ''}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "brandt-copd-smoker"))
