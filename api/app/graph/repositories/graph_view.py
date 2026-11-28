"""Nodes and edges for the admin graph view: one patient case, or all cases."""
from __future__ import annotations

from neo4j import AsyncSession


def _short(text: str | None, n: int = 60) -> str:
    text = (text or "").strip()
    return text if len(text) <= n else text[: n - 1] + "…"


async def overview(session: AsyncSession) -> dict:
    """Every case with its specialty and conversation types."""
    rows = await (
        await session.run(
            """MATCH (c:PatientCase)-[:IN_SPECIALTY]->(s:Specialty)
               OPTIONAL MATCH (c)-[:PRACTISES]->(t:CommunicationTask)
               RETURN c.id AS id, c.title AS title, c.status AS status, s.key AS specialty, s.name_en AS specialty_name,
                      collect({key: t.key, name: t.name_en}) AS tasks"""
        )
    ).data()
    nodes: dict[str, dict] = {}
    edges = []
    for r in rows:
        nodes[f"case:{r['id']}"] = {"id": f"case:{r['id']}", "kind": "case", "label": r["title"],
                                    "detail": f"{r['status']} · {r['id']}", "case_id": r["id"]}
        nodes[f"sp:{r['specialty']}"] = {"id": f"sp:{r['specialty']}", "kind": "specialty", "label": r["specialty_name"]}
        edges.append({"source": f"case:{r['id']}", "target": f"sp:{r['specialty']}", "label": "specialty"})
        for t in r["tasks"]:
            if t["key"]:
                nodes[f"task:{t['key']}"] = {"id": f"task:{t['key']}", "kind": "task", "label": t["name"]}
                edges.append({"source": f"case:{r['id']}", "target": f"task:{t['key']}", "label": "practises"})
    return {"nodes": list(nodes.values()), "edges": edges}


async def case_graph(session: AsyncSession, case_id: str) -> dict | None:
    """One case and everything it is made of."""
    record = await (
        await session.run(
            """MATCH (c:PatientCase {id: $id})-[:IN_SPECIALTY]->(s:Specialty)
               RETURN c {.id, .title, .status, .patient_name, .patient_age, .visit_type} AS c,
                      s {.key, .name_en} AS s,
                      COLLECT { MATCH (c)-[p:PRACTISES]->(t:CommunicationTask)
                                RETURN t {.key, .name_en, primary: p.primary,
                                          items: COLLECT { MATCH (t)-[:HAS_ITEM]->(i:ChecklistItem)
                                                           RETURN i {.key, .text_en, .weight} }} } AS tasks,
                      COLLECT { MATCH (c)-[sp:SPEAKS]->(l:Language) RETURN {code: l.code, level: sp.proficiency} } AS langs,
                      COLLECT { MATCH (c)-[:HAS_FACT]->(f:CaseFact) RETURN f {.id, .category, .text, .disclosure} } AS facts,
                      COLLECT { MATCH (c)-[:HAS_CHART]->(d:ChartItem) RETURN d {.id, .kind, .title} } AS chart,
                      COLLECT { MATCH (c)-[:HAS_RECORD]->(r:CaseRecord) RETURN r {.key, .kind, .title, .when} } AS records,
                      COLLECT { MATCH (c)-[:HAS_MEDIA]->(m:CaseMedia) RETURN m {.id, .kind, .title, .record_key} } AS media,
                      COLLECT { MATCH (c)-[:HAS_ITEM]->(i:ChecklistItem) RETURN i {.key, .text_en, .weight} } AS items,
                      COLLECT { MATCH (c)-[:HAS_SOLUTION]->(x:CaseSolution) RETURN x.diagnosis }[0] AS diagnosis,
                      COLLECT { MATCH (c)-[:HAS_SCENARIO]->(sc:PracticeScenario) RETURN sc {.key, .patient_says} } AS scenarios,
                      COUNT { (:Session {kind: 'patient'})-[:WITH_CASE]->(c) } AS calls,
                      COUNT { (:User)-[:COMPLETED]->(c) } AS done""",
            id=case_id,
        )
    ).single()
    if record is None:
        return None
    c = record["c"]
    root = f"case:{c['id']}"
    nodes = [{"id": root, "kind": "case", "label": c["title"], "case_id": c["id"],
              "detail": f"{c['patient_name']}, {c['patient_age']} · {c.get('visit_type') or 'new'} patient · "
                        f"{record['calls']} calls · done by {record['done']}"}]
    edges = []

    def add(node_id: str, kind: str, label: str, edge: str, detail: str | None = None, parent: str = root) -> None:
        nodes.append({"id": node_id, "kind": kind, "label": _short(label), "detail": detail or label})
        edges.append({"source": parent, "target": node_id, "label": edge})

    add(f"sp:{record['s']['key']}", "specialty", record["s"]["name_en"], "specialty")
    for t in record["tasks"]:
        tid = f"task:{t['key']}"
        add(tid, "task", t["name_en"], "main task" if t["primary"] else "task")
        for i in t["items"]:
            add(f"{tid}:{i['key']}", "checklist", i["text_en"], "checks", f"{i['text_en']} (weight {i['weight']})", tid)
    for lang in record["langs"]:
        add(f"lang:{lang['code']}", "language", lang["code"].upper(), lang["level"], f"{lang['code']}: {lang['level']}")
    for f in record["facts"]:
        add(f"fact:{f['id']}", f"fact_{f['disclosure']}", f["text"], f["category"],
            f"{f['category']} · {f['disclosure'].replace('_', ' ')}: {f['text']}")
    if record["diagnosis"]:
        add("solution", "solution", record["diagnosis"], "solution")
    for d in record["chart"]:
        add(f"doc:{d['id']}", "document", d["title"], "today", f"{d['kind']}: {d['title']}")
    for r in record["records"]:
        add(f"rec:{r['key']}", "record", r["title"], r["when"], f"{r['kind']} · {r['when']}: {r['title']}")
    for m in record["media"]:
        parent = f"rec:{m['record_key']}" if m["kind"] == "scan" and m.get("record_key") else root
        if parent != root and not any(n["id"] == parent for n in nodes):
            parent = root
        add(f"media:{m['id']}", "media", m["title"], m["kind"].replace("_", " "), f"{m['kind'].replace('_', ' ')}: {m['title']}",
            parent)
    for i in record["items"]:
        add(f"item:{i['key']}", "checklist", i["text_en"], "case point", f"{i['text_en']} (weight {i['weight']})")
    for sc in record["scenarios"]:
        add(f"sc:{sc['key']}", "scenario", sc["patient_says"], "practice")
    return {"nodes": nodes, "edges": edges}
