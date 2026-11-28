"""Seed specialties, communication tasks and patient cases from the JSON files here.

Files are validated against the schema before anything is written. Cases are
written only when new or when their seed_version went up (or with force), so
changes made in the app survive restarts.
"""
from __future__ import annotations

import json
from pathlib import Path

from neo4j import AsyncSession

from app.graph.repositories import patient_case as repo
from app.schemas.patient_case import CaseSeed, CommunicationTask, Specialty
from app.services import case_media, file_store

SEED_DIR = Path(__file__).resolve().parent


def load_specialties() -> list[Specialty]:
    return [Specialty(**s) for s in json.loads((SEED_DIR / "specialties.json").read_text(encoding="utf-8"))]


def load_tasks() -> list[CommunicationTask]:
    return [CommunicationTask(**t) for t in json.loads((SEED_DIR / "tasks.json").read_text(encoding="utf-8"))]


def load_cases() -> list[CaseSeed]:
    cases = [
        CaseSeed(**json.loads(path.read_text(encoding="utf-8")))
        for path in sorted((SEED_DIR / "cases").glob("*.json"))
    ]
    ids = [c.id for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("Two seed cases share an id")
    return cases


async def seed_all(session: AsyncSession, *, force_cases: bool = False) -> dict[str, int]:
    """Validate every file first, then write. Returns counts for the setup log."""
    specialties, tasks, cases = load_specialties(), load_tasks(), load_cases()
    known_specialties = {s.key for s in specialties}
    known_tasks = {t.key for t in tasks}
    for case in cases:
        if case.specialty not in known_specialties or not set(case.tasks) <= known_tasks:
            raise ValueError(f"Case {case.id}: unknown specialty or task")
        for item in seed_media_items(case):
            source = case_media.seed_file(case.id, item["source_file"])
            if not source.is_file():
                raise ValueError(f"Case {case.id}: seed media file {item['source_file']} is missing")
            # Type and storage name too: a failure while writing would leave a case half updated.
            try:
                _, ext = case_media.check(source.read_bytes(), sound=item["kind"] == "finding_sound",
                                          document=item["kind"] == "scan")
            except case_media.MediaRejected as exc:
                raise ValueError(f"Case {case.id}: {item['source_file']}: {exc}") from exc
            if not file_store.valid_name(case_media.AREA, case_media.file_name(case.id, item["id"], ext)):
                raise ValueError(f"Case {case.id}: {item['source_file']} cannot be stored")
    for specialty in specialties:
        await repo.upsert_specialty(session, specialty)
    for task in tasks:
        await repo.upsert_task(session, task)
    counts = {"specialties": len(specialties), "tasks": len(tasks), "created": 0, "updated": 0, "kept": 0}
    counts["media"] = 0
    for case in cases:
        result = await repo.upsert_case(session, case, force=force_cases)
        counts[result] += 1
        # A case an admin edited is kept as it is, its files too.
        if result != "kept":
            counts["media"] += await sync_seed_media(session, case)
    return counts


def seed_media_items(case: CaseSeed) -> list[dict]:
    """The case's seed files: scans of its records and examination images and sounds."""
    scans = [
        {"id": f"seed-{r.id}", "kind": "scan", "title": r.title, "description": r.scan_credit, "record_key": r.id,
         "trigger": None, "source_file": r.scan}
        for r in case.records if r.scan
    ] + [
        # More files of a record (PDF report, every image); ids keep their order.
        {"id": f"seed-{r.id}-{i:02d}", "kind": "scan", "title": a.title, "description": a.credit, "record_key": r.id,
         "trigger": None, "source_file": a.file}
        for r in case.records for i, a in enumerate(r.attachments)
    ]
    findings = [
        {"id": f"seed-{f.id}", "kind": "finding_image" if f.kind == "image" else "finding_sound", "title": f.title,
         "description": f.credit, "record_key": None, "trigger": f.trigger, "source_file": f.file}
        for f in case.findings
    ]
    return scans + findings


async def sync_seed_media(session: AsyncSession, case: CaseSeed) -> int:
    """Copy seed files into file storage and register them; admin uploads are left alone."""
    items = []
    for item in seed_media_items(case):
        data = case_media.seed_file(case.id, item.pop("source_file")).read_bytes()
        content_type, ext = case_media.check(data, sound=item["kind"] == "finding_sound", document=item["kind"] == "scan")
        name = case_media.file_name(case.id, item["id"], ext)
        await case_media.store(name, data, content_type)
        items.append({**item, "file": name, "content_type": content_type, "size": len(data)})
    for gone in await repo.replace_seed_media(session, case.id, items):
        await case_media.delete(gone)
    return len(items)
