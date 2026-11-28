"""Graph view queries against a local Neo4j (seed cases)."""
from app.graph.repositories import graph_view
from app.graph.seed.cases_loader import seed_all


def test_overview_and_case_graph(with_session):
    async def body(session):
        await seed_all(session)
        over = await graph_view.overview(session)
        kinds = {n["kind"] for n in over["nodes"]}
        assert {"case", "specialty", "task"} <= kinds
        assert any(e["target"] == "sp:neurologie" and e["source"] == "case:okafor-epilepsy-medication" for e in over["edges"])
        g = await graph_view.case_graph(session, "okafor-epilepsy-medication")
        ids = {n["id"] for n in g["nodes"]}
        assert {"case:okafor-epilepsy-medication", "rec:mri", "media:seed-mri", "solution"} <= ids
        assert {"source": "rec:mri", "target": "media:seed-mri", "label": "scan"} in g["edges"]
        assert any(n["kind"] == "fact_after_trust" for n in g["nodes"])
        targets = {e["target"] for e in g["edges"]}
        assert ids - targets == {"case:okafor-epilepsy-medication"}  # every node hangs off the case
        assert await graph_view.case_graph(session, "nope") is None

    with_session(body)
