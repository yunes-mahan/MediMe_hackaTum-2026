"""POST /contribute/extract-text: roles matched to the company's, Good to know and language in the draft."""
from fastapi.testclient import TestClient

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.main import app
from app.routers import contribute as router
from app.schemas.catalog import RoleOut
from app.services.contribution_extract import FoundInsight, FoundQuestion, FoundRoleTitle, _Extraction


def test_draft_with_two_roles_one_existing(monkeypatch):
    found = _Extraction(
        company_name="volkswagen", company_industry=None, company_hq=None, company_website=None,
        roles=[FoundRoleTitle(title="BI Consultant", seniority="Senior"), FoundRoleTitle(title="Data Engineer", seniority=None)],
        interview_language="de", language_source="stated", unclear_names=[],
        insights=[FoundInsight(text="Sei 5 Minuten vorher da", kind="preparation", role_index=None, language="de")],
        questions=[FoundQuestion(text="Was ist DAX genau?", type="technical", asked_in_real_interview=True,
                                 role_index=0, language="de", answer_tip=None)],
    )

    async def extract(_client, _text, _file_name=None):
        return found

    async def find_company(_s, _name):
        return "Volkswagen"

    async def list_roles(_s, _company):
        return [RoleOut(id="vw-bi", title="bi consultant")]

    monkeypatch.setattr(router, "extract_contribution", extract)
    monkeypatch.setattr(router.repo, "find_company", find_company)
    monkeypatch.setattr(router.role_repo, "list_roles_by_company", list_roles)
    monkeypatch.setattr(router, "get_azure_openai_client", lambda: None)
    app.dependency_overrides[get_neo4j_session] = lambda: None
    app.dependency_overrides[current_user] = lambda: None
    try:
        draft = TestClient(app).post("/contribute/extract-text", json={"text": "x" * 30}).json()
    finally:
        app.dependency_overrides.clear()
    assert draft["company_name"] == "Volkswagen" and draft["company_exists"] is True
    assert draft["roles"] == [
        {"title": "BI Consultant", "seniority": None, "existing_id": "vw-bi"},  # existing: no seniority change
        {"title": "Data Engineer", "seniority": None, "existing_id": None},
    ]
    assert (draft["interview_language"], draft["language_source"]) == ("de", "stated")
    assert draft["tips"] == [{"text": "Sei 5 Minuten vorher da", "kind": "preparation", "language": "de", "role_index": None}]
    assert draft["questions"][0]["role_index"] == 0 and draft["role_suggestions"] == []
