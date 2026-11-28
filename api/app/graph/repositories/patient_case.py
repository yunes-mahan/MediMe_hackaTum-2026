"""Patient cases in the graph: specialties, communication tasks, cases and their parts.

Student-facing reads (`list_cases`, `get_chart`) never touch facts, the
solution or the checklist. `get_full` reads everything, for the patient prompt
(which leaves out the solution), the grader and admins.
"""
from __future__ import annotations

from typing import Literal

from neo4j import AsyncSession, AsyncManagedTransaction

from app.schemas.patient_case import (
    CaseMediaOut,
    PatientPersona,
    PracticeScenario,
    ScenarioOut,
    CaseChart,
    CaseFull,
    CaseSeed,
    CaseSummary,
    ChecklistItem,
    CommunicationTask,
    SimulationSettings,
    Specialty,
    SpecialtyOut,
    TaskOut,
)

from app.services.case_media import sign_chart

UpsertResult = Literal["created", "updated", "kept"]

# ---------- Writing ----------


async def upsert_specialty(session: AsyncSession, specialty: Specialty) -> None:
    await session.run(
        "MERGE (s:Specialty {key: $key}) SET s.name_de = $name_de, s.name_en = $name_en",
        **specialty.model_dump(),
    )


async def upsert_task(session: AsyncSession, task: CommunicationTask) -> None:
    """The task and its checklist template (items no longer listed are removed)."""
    items = [
        {**item.model_dump(), "scoped_id": f"{task.key}:{item.id}", "position": i}
        for i, item in enumerate(task.checklist)
    ]

    async def write(tx: AsyncManagedTransaction) -> None:
        await tx.run(
            """MERGE (t:CommunicationTask {key: $key})
               SET t.name_de = $name_de, t.name_en = $name_en, t.framework = $framework,
                   t.description_en = $description_en
               WITH t
               OPTIONAL MATCH (t)-[:HAS_ITEM]->(old:ChecklistItem) WHERE NOT old.id IN $ids
               DETACH DELETE old""",
            key=task.key, name_de=task.name_de, name_en=task.name_en, framework=task.framework,
            description_en=task.description_en, ids=[i["scoped_id"] for i in items],
        )
        await tx.run(
            """MATCH (t:CommunicationTask {key: $key})
               UNWIND $items AS item
               MERGE (i:ChecklistItem {id: item.scoped_id})
               SET i.key = item.id, i.text_en = item.text_en, i.text_de = item.text_de,
                   i.weight = item.weight, i.position = item.position
               MERGE (t)-[:HAS_ITEM]->(i)""",
            key=task.key, items=items,
        )

    await session.execute_write(write)


async def seed_version(session: AsyncSession, case_id: str) -> int | None:
    record = await (
        await session.run("MATCH (c:PatientCase {id: $id}) RETURN coalesce(c.seed_version, 0) AS v", id=case_id)
    ).single()
    return record["v"] if record else None


async def upsert_case(
    session: AsyncSession,
    case: CaseSeed,
    *,
    force: bool = False,
    status: str = "published",
    source: str = "seed",
    verified: bool = True,
    source_urls: list[str] | None = None,
    created_by: str | None = None,
) -> UpsertResult:
    """Write a case. Seeds are kept as they are when they exist with the same or a newer
    seed version (edits made in the app survive restarts), unless `force`."""
    stored = await seed_version(session, case.id)
    if stored is not None and stored >= case.seed_version and not force:
        return "kept"
    p, sim = case.patient, case.simulation
    props = {
        "title": case.title, "language": case.language, "summary": case.summary,
        "student_task": case.student_task, "difficulty": case.difficulty, "status": status,
        "hint": case.hint, "visit_type": case.visit.type, "visit_reason": case.visit.reason,
        "visit_booked_as": case.visit.booked_as,
        "source": source, "verified": verified, "seed_version": case.seed_version,
        "source_urls": source_urls or [],
        "patient_name": p.name, "patient_age": p.age, "patient_sex": p.sex, "patient_occupation": p.occupation,
        "patient_emotional_state": p.emotional_state, "patient_health_literacy": p.health_literacy,
        "patient_speech_style": p.speech_style, "patient_background": p.background,
        "patient_speaks_for": p.speaks_for, "patient_accent": p.accent,
        "patient_accent_strength": p.accent_strength, "patient_grammar_mistakes": p.grammar_mistakes,
        "patient_filler_words": p.filler_words, "patient_talkativeness": p.talkativeness,
        "patient_mood_shift": p.mood_shift,
        "sim_voice": sim.voice, "sim_speed": sim.speed, "sim_disclosure_strictness": sim.disclosure_strictness,
        "sim_opening_line": sim.opening_line, "sim_time_limit_minutes": sim.time_limit_minutes,
        "sim_extra_prompt": sim.extra_prompt, "sim_avatar": sim.avatar,
    }

    async def write(tx: AsyncManagedTransaction) -> None:
        # Parts are replaced as a whole: a seed is the complete case.
        await tx.run(
            """MERGE (c:PatientCase {id: $id})
               ON CREATE SET c.created_at = datetime(), c.created_by = $created_by
               SET c += $props, c.updated_at = datetime()
               WITH c
               OPTIONAL MATCH (c)-[:HAS_FACT|HAS_CHART|HAS_SOLUTION|HAS_ITEM|HAS_SCENARIO|HAS_RECORD]->(part)
               DETACH DELETE part""",
            id=case.id, props=props, created_by=created_by,
        )
        await tx.run(
            """MATCH (c:PatientCase {id: $id})
               OPTIONAL MATCH (c)-[r:IN_SPECIALTY|PRACTISES|SPEAKS]->()
               DELETE r""",
            id=case.id,
        )
        found = await (
            await tx.run(
                """MATCH (c:PatientCase {id: $id}), (s:Specialty {key: $specialty})
                   MERGE (c)-[:IN_SPECIALTY]->(s)
                   WITH c
                   UNWIND range(0, size($tasks) - 1) AS i
                   MATCH (t:CommunicationTask {key: $tasks[i]})
                   MERGE (c)-[p:PRACTISES]->(t) SET p.primary = (i = 0)
                   RETURN count(t) AS tasks""",
                id=case.id, specialty=case.specialty, tasks=case.tasks,
            )
        ).single()
        if not found or found["tasks"] != len(case.tasks):
            raise ValueError(f"Case {case.id}: unknown specialty '{case.specialty}' or task in {case.tasks}")
        await tx.run(
            """MATCH (c:PatientCase {id: $id})
               UNWIND $languages AS lang
               MERGE (l:Language {code: lang.code})
               MERGE (c)-[s:SPEAKS]->(l) SET s.proficiency = lang.proficiency, s.position = lang.position""",
            id=case.id, languages=[{**lang.model_dump(), "position": i} for i, lang in enumerate(case.languages)],
        )
        # Separate statements: an empty list must not skip what follows.
        await tx.run(
            """MATCH (c:PatientCase {id: $id})
               UNWIND $chart AS item
               CREATE (c)-[:HAS_CHART]->(:ChartItem {id: $id + ':chart:' + toString(item.position),
                       kind: item.kind, title: item.title, content: item.content, folder: item.folder,
                       position: item.position})""",
            id=case.id, chart=[{**e.model_dump(), "position": i} for i, e in enumerate(case.chart)],
        )
        await tx.run(
            """MATCH (c:PatientCase {id: $id})
               UNWIND $records AS r
               CREATE (c)-[:HAS_RECORD]->(:CaseRecord {id: $id + ':record:' + r.id, key: r.id, when: r.when,
                       kind: r.kind, title: r.title, content: r.content, folder: r.folder,
                       after_call: r.after_call, patient_memory: r.patient_memory, position: r.position})""",
            id=case.id,
            records=[{**r.model_dump(exclude={"scan", "scan_credit", "attachments"}), "position": i}
                     for i, r in enumerate(case.records)],
        )
        await tx.run(
            """MATCH (c:PatientCase {id: $id})
               UNWIND $facts AS fact
               CREATE (c)-[:HAS_FACT]->(:CaseFact {id: $id + ':fact:' + toString(fact.position),
                       category: fact.category, text: fact.text, disclosure: fact.disclosure,
                       position: fact.position})""",
            id=case.id, facts=[{**f.model_dump(), "position": i} for i, f in enumerate(case.facts)],
        )
        await tx.run(
            """MATCH (c:PatientCase {id: $id})
               CREATE (c)-[:HAS_SOLUTION]->(:CaseSolution {diagnosis: $s.diagnosis, differentials: $s.differentials,
                       key_facts: $s.key_facts, management: $s.management,
                       communication_steps: $s.communication_steps})
               WITH c
               UNWIND $items AS item
               CREATE (c)-[:HAS_ITEM]->(:ChecklistItem {id: $id + ':' + item.id, key: item.id,
                       text_en: item.text_en, text_de: item.text_de, weight: item.weight, position: item.position})""",
            id=case.id, s=case.solution.model_dump(),
            items=[{**i.model_dump(), "position": n} for n, i in enumerate(case.checklist_extra)],
        )
        await tx.run(
            """MATCH (c:PatientCase {id: $id})
               UNWIND $scenarios AS sc
               CREATE (c)-[:HAS_SCENARIO]->(:PracticeScenario {id: $id + ':' + sc.id, key: sc.id,
                       situation: sc.situation, patient_says: sc.patient_says, good_points: sc.good_points,
                       pitfalls: sc.pitfalls, position: sc.position})""",
            id=case.id, scenarios=[{**sc.model_dump(), "position": n} for n, sc in enumerate(case.scenarios)],
        )

    await session.execute_write(write)
    return "created" if stored is None else "updated"


# ---------- Reading ----------

# Case card fields; expects `c` (case) and `s` (its specialty) in scope.
_SUMMARY = """
OPTIONAL MATCH (c)-[p:PRACTISES]->(t:CommunicationTask)
WITH c, s, t, p ORDER BY p.primary DESC, t.key
WITH c, s, [x IN collect(t {.key, .name_de, .name_en, .framework}) WHERE x IS NOT NULL] AS tasks
OPTIONAL MATCH (c)-[sp:SPEAKS]->(l:Language)
WITH c, s, tasks, sp, l ORDER BY coalesce(sp.position, 0)
WITH c, s, tasks, [x IN collect({code: l.code, proficiency: sp.proficiency}) WHERE x.code IS NOT NULL] AS languages
"""
_SUMMARY_FIELDS = """
c.id AS id, c.title AS title, c.language AS language, s {.key, .name_de, .name_en} AS specialty,
tasks, coalesce(c.difficulty, 2) AS difficulty, c.summary AS summary, c.patient_name AS patient_name,
c.patient_age AS patient_age, c.patient_sex AS patient_sex, languages,
coalesce(c.status, 'draft') AS status, coalesce(c.verified, false) AS verified
"""


async def list_specialties(session: AsyncSession) -> list[SpecialtyOut]:
    result = await session.run(
        """MATCH (s:Specialty)
           OPTIONAL MATCH (c:PatientCase {status: 'published'})-[:IN_SPECIALTY]->(s)
           RETURN s.key AS key, s.name_de AS name_de, s.name_en AS name_en, count(c) AS case_count
           ORDER BY s.name_en"""
    )
    return [SpecialtyOut(**r) for r in await result.data()]


async def list_tasks(session: AsyncSession) -> list[TaskOut]:
    result = await session.run(
        "MATCH (t:CommunicationTask) RETURN t.key AS key, t.name_de AS name_de, t.name_en AS name_en, "
        "t.framework AS framework ORDER BY t.name_en"
    )
    return [TaskOut(**r) for r in await result.data()]


async def list_cases(
    session: AsyncSession, *, specialty: str | None = None, task: str | None = None, include_drafts: bool = False
) -> list[CaseSummary]:
    result = await session.run(
        f"""MATCH (c:PatientCase)-[:IN_SPECIALTY]->(s:Specialty)
            WHERE ($specialty IS NULL OR s.key = $specialty)
              AND ($drafts OR c.status = 'published')
              AND ($task IS NULL OR EXISTS {{ (c)-[:PRACTISES]->(:CommunicationTask {{key: $task}}) }})
            {_SUMMARY}
            RETURN {_SUMMARY_FIELDS}
            ORDER BY s.name_en, c.difficulty, c.title""",
        specialty=specialty, task=task, drafts=include_drafts,
    )
    return [CaseSummary(**r) for r in await result.data()]


async def random_case_id(session: AsyncSession, *, specialty: str | None = None, task: str | None = None) -> str | None:
    record = await (
        await session.run(
            """MATCH (c:PatientCase {status: 'published'})-[:IN_SPECIALTY]->(s:Specialty)
               WHERE ($specialty IS NULL OR s.key = $specialty)
                 AND ($task IS NULL OR EXISTS { (c)-[:PRACTISES]->(:CommunicationTask {key: $task}) })
               RETURN c.id AS id ORDER BY rand() LIMIT 1""",
            specialty=specialty, task=task,
        )
    ).single()
    return record["id"] if record else None


# Records carry the scan's file name in scan_url; get_chart / get_full turn it into a link.
_CHART_FIELDS = """
, c.student_task AS student_task, c.patient_occupation AS occupation, c.hint AS hint,
{type: coalesce(c.visit_type, 'new'), reason: coalesce(c.visit_reason, ''),
 booked_as: coalesce(c.visit_booked_as, '')} AS visit,
coalesce(c.sim_time_limit_minutes, 12) AS time_limit_minutes, c.sim_avatar AS avatar,
COLLECT {
    MATCH (c)-[:HAS_CHART]->(ci:ChartItem)
    WITH ci ORDER BY ci.position
    RETURN ci {.id, .kind, .title, .content, .folder}
} AS chart,
COLLECT {
    MATCH (c)-[:HAS_RECORD]->(r:CaseRecord) WHERE $after_call OR NOT coalesce(r.after_call, false)
    WITH c, r ORDER BY r.position
    WITH c, r, COLLECT { MATCH (c)-[:HAS_MEDIA]->(m:CaseMedia {kind: 'scan', record_key: r.key})
                         WITH m ORDER BY m.created_at, m.id RETURN m } AS scans
    RETURN r {id: r.key, .when, .kind, .title, .content, .folder, .patient_memory, after_call: coalesce(r.after_call, false),
              scan_url: scans[0].file, scan_credit: scans[0].description,
              files: [m IN scans | {url: m.file, title: m.title, content_type: m.content_type, credit: m.description}]}
} AS records
"""


async def get_chart(
    session: AsyncSession, case_id: str, *, include_drafts: bool = False, include_after_call: bool = False
) -> CaseChart | None:
    """What the student sees: no facts, no solution, no checklist; results of the visit only after the call."""
    record = await (
        await session.run(
            f"""MATCH (c:PatientCase {{id: $id}})-[:IN_SPECIALTY]->(s:Specialty)
                WHERE $drafts OR c.status = 'published'
                {_SUMMARY}
                RETURN {_SUMMARY_FIELDS} {_CHART_FIELDS}""",
            id=case_id, drafts=include_drafts, after_call=include_after_call,
        )
    ).single()
    if not record:
        return None
    chart = CaseChart(**record)
    for r in chart.records:
        r.patient_memory = None  # for the patient prompt only; it would tell the student what to ask
    return sign_chart(chart)


async def get_full(session: AsyncSession, case_id: str) -> CaseFull | None:
    """Everything, for the patient prompt (which drops the solution), the grader and admins."""
    record = await (
        await session.run(
            f"""MATCH (c:PatientCase {{id: $id}})-[:IN_SPECIALTY]->(s:Specialty)
                {_SUMMARY}
                RETURN {_SUMMARY_FIELDS} {_CHART_FIELDS},
                {{name: c.patient_name, age: c.patient_age, sex: c.patient_sex, occupation: c.patient_occupation,
                  emotional_state: c.patient_emotional_state, health_literacy: c.patient_health_literacy,
                  speech_style: c.patient_speech_style, background: c.patient_background,
                  speaks_for: c.patient_speaks_for, accent: c.patient_accent,
                  accent_strength: coalesce(c.patient_accent_strength, 'light'),
                  grammar_mistakes: coalesce(c.patient_grammar_mistakes, 'auto'),
                  filler_words: coalesce(c.patient_filler_words, 'some'),
                  talkativeness: coalesce(c.patient_talkativeness, 'normal'),
                  mood_shift: c.patient_mood_shift}} AS patient,
                COLLECT {{
                    MATCH (c)-[:HAS_FACT]->(f:CaseFact) WITH f ORDER BY f.position
                    RETURN f {{.category, .text, .disclosure}}
                }} AS facts,
                COLLECT {{ MATCH (c)-[:HAS_SOLUTION]->(sol:CaseSolution) RETURN sol {{.*}} }}[0] AS solution,
                COLLECT {{
                    MATCH (c)-[p:PRACTISES]->(:CommunicationTask)-[:HAS_ITEM]->(i:ChecklistItem)
                    WITH p, i ORDER BY p.primary DESC, i.position
                    RETURN i {{id: i.key, .text_en, .text_de, .weight}}
                }} + COLLECT {{
                    MATCH (c)-[:HAS_ITEM]->(i:ChecklistItem)
                    WITH i ORDER BY i.position
                    RETURN i {{id: i.key, .text_en, .text_de, .weight}}
                }} AS checklist,
                {{voice: coalesce(c.sim_voice, 'alloy'), speed: coalesce(c.sim_speed, 1.0),
                  disclosure_strictness: coalesce(c.sim_disclosure_strictness, 'normal'),
                  opening_line: c.sim_opening_line, time_limit_minutes: coalesce(c.sim_time_limit_minutes, 12),
                  extra_prompt: c.sim_extra_prompt, avatar: c.sim_avatar}} AS simulation,
                coalesce(c.source, 'admin') AS source""",
            id=case_id, after_call=True,
        )
    ).single()
    if record is None:
        return None
    data = dict(record)
    data["checklist"] = _unique_items(data["checklist"])
    return sign_chart(CaseFull(**data))


def _unique_items(items: list[dict]) -> list[ChecklistItem]:
    """Two tasks may share an item key (e.g. 'close'): keep the first."""
    seen: set[str] = set()
    out = []
    for item in items:
        if item["id"] not in seen:
            seen.add(item["id"])
            out.append(ChecklistItem(**item))
    return out


async def set_simulation(session: AsyncSession, case_id: str, settings: SimulationSettings) -> bool:
    """Admin: how the patient is played (voice, speed, strictness, opening line, time, extra prompt)."""
    record = await (
        await session.run(
            """MATCH (c:PatientCase {id: $id})
               SET c.sim_voice = $s.voice, c.sim_speed = $s.speed,
                   c.sim_disclosure_strictness = $s.disclosure_strictness, c.sim_opening_line = $s.opening_line,
                   c.sim_time_limit_minutes = $s.time_limit_minutes, c.sim_extra_prompt = $s.extra_prompt,
                   c.sim_avatar = $s.avatar, c.updated_at = datetime()
               RETURN c.id AS id""",
            id=case_id, s=settings.model_dump(),
        )
    ).single()
    return record is not None


async def set_persona(session: AsyncSession, case_id: str, p: PatientPersona) -> bool:
    """Admin: who the patient is and how they sound."""
    record = await (
        await session.run(
            """MATCH (c:PatientCase {id: $id})
               SET c.patient_name = $p.name, c.patient_age = $p.age, c.patient_sex = $p.sex,
                   c.patient_occupation = $p.occupation, c.patient_emotional_state = $p.emotional_state,
                   c.patient_health_literacy = $p.health_literacy, c.patient_speech_style = $p.speech_style,
                   c.patient_background = $p.background, c.patient_speaks_for = $p.speaks_for,
                   c.patient_accent = $p.accent, c.patient_accent_strength = $p.accent_strength,
                   c.patient_grammar_mistakes = $p.grammar_mistakes, c.patient_filler_words = $p.filler_words,
                   c.patient_talkativeness = $p.talkativeness, c.patient_mood_shift = $p.mood_shift,
                   c.updated_at = datetime()
               RETURN c.id AS id""",
            id=case_id, p=p.model_dump(),
        )
    ).single()
    return record is not None


async def set_status(session: AsyncSession, case_id: str, status: str) -> bool:
    """Admin: publish a case (students see it) or set it back to draft."""
    record = await (
        await session.run(
            "MATCH (c:PatientCase {id: $id}) SET c.status = $status, c.verified = ($status = 'published' OR "
            "coalesce(c.verified, false)), c.updated_at = datetime() RETURN c.id AS id",
            id=case_id, status=status,
        )
    ).single()
    return record is not None


async def list_scenarios(session: AsyncSession, case_id: str) -> list[ScenarioOut]:
    """Practice scenarios of a published case, without the expected points."""
    result = await session.run(
        """MATCH (c:PatientCase {id: $id, status: 'published'})-[:HAS_SCENARIO]->(s:PracticeScenario)
           RETURN s.key AS id, s.situation AS situation, s.patient_says AS patient_says ORDER BY s.position""",
        id=case_id,
    )
    return [ScenarioOut(**r) for r in await result.data()]


async def get_scenario(session: AsyncSession, case_id: str, scenario_id: str) -> PracticeScenario | None:
    """One scenario with its expected points, for grading."""
    record = await (
        await session.run(
            """MATCH (c:PatientCase {id: $id, status: 'published'})-[:HAS_SCENARIO]->(s:PracticeScenario {key: $key})
               RETURN s.key AS id, s.situation AS situation, s.patient_says AS patient_says,
                      s.good_points AS good_points, coalesce(s.pitfalls, []) AS pitfalls""",
            id=case_id, key=scenario_id,
        )
    ).single()
    return PracticeScenario(**record) if record else None


async def case_meta(session: AsyncSession, case_id: str) -> dict | None:
    """Status, source, verified and source links: kept when an admin edits the content."""
    return await (
        await session.run(
            """MATCH (c:PatientCase {id: $id})
               RETURN coalesce(c.status, 'draft') AS status, coalesce(c.source, 'admin') AS source,
                      coalesce(c.verified, false) AS verified, coalesce(c.source_urls, []) AS source_urls,
                      coalesce(c.seed_version, 1) AS seed_version""",
            id=case_id,
        )
    ).single()


async def get_seed(session: AsyncSession, case_id: str) -> CaseSeed | None:
    """The whole case in seed form, for editing as JSON."""
    full = await get_full(session, case_id)
    meta = await case_meta(session, case_id)
    if full is None or meta is None:
        return None
    record = await (
        await session.run(
            """MATCH (c:PatientCase {id: $id})
               RETURN COLLECT {
                   MATCH (c)-[:HAS_ITEM]->(i:ChecklistItem)
                   WITH i ORDER BY i.position
                   RETURN i {id: i.key, .text_en, .text_de, .weight}
               } AS extra,
               COLLECT {
                   MATCH (c)-[:HAS_SCENARIO]->(s:PracticeScenario)
                   WITH s ORDER BY s.position
                   RETURN s {id: s.key, .situation, .patient_says, .good_points, pitfalls: coalesce(s.pitfalls, [])}
               } AS scenarios""",
            id=case_id,
        )
    ).single()
    return CaseSeed(
        id=full.id, seed_version=meta["seed_version"], title=full.title, language=full.language,
        specialty=full.specialty.key, tasks=[t.key for t in full.tasks], difficulty=full.difficulty,
        summary=full.summary, student_task=full.student_task, hint=full.hint, visit=full.visit,
        records=[{"id": r.id, "when": r.when, "kind": r.kind, "title": r.title, "content": r.content,
                  "folder": r.folder, "after_call": r.after_call, "patient_memory": r.patient_memory}
                 for r in full.records],
        patient=full.patient, languages=full.languages,
        chart=[{"kind": c.kind, "title": c.title, "content": c.content, "folder": c.folder} for c in full.chart],
        facts=full.facts, solution=full.solution, checklist_extra=record["extra"],
        simulation=full.simulation, scenarios=record["scenarios"],
    )


async def delete_case(session: AsyncSession, case_id: str) -> list[str] | None:
    """Remove a case and its parts; returns its media files to delete (None if there was no case).
    Past calls keep their transcript and feedback."""
    record = await (
        await session.run(
            """MATCH (c:PatientCase {id: $id})
               WITH c, COLLECT { MATCH (c)-[:HAS_MEDIA]->(m:CaseMedia) RETURN m.file } AS files
               OPTIONAL MATCH (c)-[:HAS_FACT|HAS_CHART|HAS_SOLUTION|HAS_ITEM|HAS_SCENARIO|HAS_RECORD|HAS_MEDIA]->(part)
               DETACH DELETE part
               WITH DISTINCT c, files
               DETACH DELETE c
               RETURN files""",
            id=case_id,
        )
    ).single()
    return record["files"] if record else None


# ---------- Media (scans, examination images and sounds) ----------

_MEDIA = """m {.id, .kind, .title, .description, record_id: m.record_key, .trigger, .content_type, .size,
           source: coalesce(m.source, 'admin'), url: m.file}"""


async def replace_seed_media(session: AsyncSession, case_id: str, items: list[dict]) -> list[str]:
    """Seed media of a case is replaced as a whole (admin uploads stay). Returns files no longer used."""
    record = await (
        await session.run(
            """MATCH (c:PatientCase {id: $id})
               OPTIONAL MATCH (c)-[:HAS_MEDIA]->(old:CaseMedia {source: 'seed'})
               WITH c, collect(old) AS olds, [o IN collect(old.file) WHERE NOT o IN $files] AS gone
               FOREACH (o IN olds | DETACH DELETE o)
               WITH c, gone
               UNWIND (CASE WHEN size($items) = 0 THEN [null] ELSE $items END) AS item
               FOREACH (_ IN CASE WHEN item IS NULL THEN [] ELSE [1] END |
                   CREATE (c)-[:HAS_MEDIA]->(:CaseMedia {id: item.id, case_id: $id, kind: item.kind,
                           title: item.title, description: item.description, record_key: item.record_key,
                           trigger: item.trigger,
                           file: item.file, content_type: item.content_type, size: item.size,
                           source: 'seed', created_at: datetime()}))
               RETURN DISTINCT gone""",
            id=case_id, items=items, files=[i["file"] for i in items],
        )
    ).single()
    return record["gone"] if record else []


async def drop_orphan_scans(session: AsyncSession, case_id: str, record_keys: list[str]) -> list[str]:
    """Scans whose record no longer exists are removed; returns their files to delete."""
    record = await (
        await session.run(
            """MATCH (:PatientCase {id: $id})-[:HAS_MEDIA]->(m:CaseMedia {kind: 'scan'})
               WHERE NOT m.record_key IN $keys
               WITH collect(m) AS gone, collect(m.file) AS files
               FOREACH (m IN gone | DETACH DELETE m)
               RETURN files""",
            id=case_id, keys=record_keys,
        )
    ).single()
    return record["files"] if record else []


async def list_media(session: AsyncSession, case_id: str) -> list[CaseMediaOut]:
    """All files of a case; `url` holds the file name (routers make it a link)."""
    result = await session.run(
        f"""MATCH (:PatientCase {{id: $id}})-[:HAS_MEDIA]->(m:CaseMedia)
            RETURN {_MEDIA} AS m ORDER BY m.kind, m.created_at""",
        id=case_id,
    )
    return [CaseMediaOut(**r["m"]) for r in await result.data()]


async def get_media(session: AsyncSession, case_id: str, media_id: str) -> CaseMediaOut | None:
    record = await (
        await session.run(
            f"MATCH (:PatientCase {{id: $id}})-[:HAS_MEDIA]->(m:CaseMedia {{id: $mid}}) RETURN {_MEDIA} AS m",
            id=case_id, mid=media_id,
        )
    ).single()
    return CaseMediaOut(**record["m"]) if record else None


async def add_media(session: AsyncSession, case_id: str, props: dict) -> CaseMediaOut | None:
    record = await (
        await session.run(
            f"""MATCH (c:PatientCase {{id: $id}})
                CREATE (c)-[:HAS_MEDIA]->(m:CaseMedia {{case_id: $id, source: 'admin', created_at: datetime()}})
                SET m += $props
                RETURN {_MEDIA} AS m""",
            id=case_id, props=props,
        )
    ).single()
    return CaseMediaOut(**record["m"]) if record else None


async def update_media(session: AsyncSession, case_id: str, media_id: str, props: dict) -> tuple[CaseMediaOut, str | None] | None:
    """Change fields (or the file); returns the media and the previous file name."""
    record = await (
        await session.run(
            f"""MATCH (:PatientCase {{id: $id}})-[:HAS_MEDIA]->(m:CaseMedia {{id: $mid}})
                WITH m, m.file AS old_file
                SET m += $props, m.updated_at = datetime()
                RETURN {_MEDIA} AS m, old_file""",
            id=case_id, mid=media_id, props=props,
        )
    ).single()
    return (CaseMediaOut(**record["m"]), record["old_file"]) if record else None


async def delete_media(session: AsyncSession, case_id: str, media_id: str) -> str | None:
    """Removes the entry; returns its file name to delete (None if not found)."""
    record = await (
        await session.run(
            """MATCH (:PatientCase {id: $id})-[:HAS_MEDIA]->(m:CaseMedia {id: $mid})
               WITH m, m.file AS file
               DETACH DELETE m
               RETURN file""",
            id=case_id, mid=media_id,
        )
    ).single()
    return record["file"] if record else None
