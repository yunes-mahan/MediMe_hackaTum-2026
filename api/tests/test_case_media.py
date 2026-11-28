"""Case media: types come from the content, sizes are limited, admins manage the files."""
import pytest
from fastapi.testclient import TestClient

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.main import app
from app.routers import cases_media as router
from app.schemas.patient_case import CaseMediaOut
from app.schemas.user import UserOut
from app.services import case_media

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
WAV = b"RIFF\x00\x00\x00\x00WAVEfmt " + b"\x00" * 100
MP3 = b"ID3\x04" + b"\x00" * 100


@pytest.mark.parametrize(("data", "expected"), [
    (PNG, "image/png"), (b"\xff\xd8\xff\xe0" + b"\x00" * 20, "image/jpeg"),
    (b"RIFF\x00\x00\x00\x00WEBPVP8 ", "image/webp"), (WAV, "audio/wav"), (MP3, "audio/mpeg"),
    (b"OggS" + b"\x00" * 20, "audio/ogg"), (b"<html><script>", None), (b"%PDF-1.7", "application/pdf"),
])
def test_type_is_detected_from_content(data, expected):
    assert case_media.sniff(data) == expected


def test_kind_and_size_are_checked():
    assert case_media.check(PNG, sound=False) == ("image/png", "png")
    assert case_media.check(WAV, sound=True) == ("audio/wav", "wav")
    with pytest.raises(case_media.MediaRejected):
        case_media.check(WAV, sound=False)  # a sound is not an image
    with pytest.raises(case_media.MediaRejected):
        case_media.check(PNG + b"\x00" * case_media.MAX_IMAGE_BYTES, sound=False)


def test_read_link_is_stable_within_the_hour():
    from datetime import datetime, timezone
    a = case_media.read_link("demo-case/abc.png", datetime(2026, 11, 28, 10, 5, tzinfo=timezone.utc))
    b = case_media.read_link("demo-case/abc.png", datetime(2026, 11, 28, 10, 55, tzinfo=timezone.utc))
    assert a == b and "/files/case-media/demo-case/abc.png" in a and "mode=r" in a


ADMIN = UserOut(id="a", email="a@x.com", name="Ada", role="admin", status="active")


@pytest.fixture
def api(monkeypatch):
    store: dict[str, dict] = {}
    files: dict[str, bytes] = {}

    def out(m):
        return CaseMediaOut(id=m["id"], kind=m["kind"], title=m["title"], description=m.get("description"),
                            record_id=m.get("record_key"), content_type=m["content_type"], size=m["size"],
                            source=m.get("source", "admin"), url=m["file"])

    async def add_media(_s, case_id, props):
        if case_id != "demo-case":
            return None
        store[props["id"]] = props
        return out(props)

    async def get_media(_s, case_id, mid):
        return out(store[mid]) if mid in store else None

    async def update_media(_s, case_id, mid, props):
        if mid not in store:
            return None
        old = store[mid]["file"]
        store[mid].update(props)
        return out(store[mid]), old

    async def delete_media(_s, case_id, mid):
        m = store.pop(mid, None)
        return m["file"] if m else None

    async def save(name, data, content_type):
        files[name] = data

    async def remove(name):
        files.pop(name, None)

    for name, fn in [("add_media", add_media), ("get_media", get_media), ("update_media", update_media),
                     ("delete_media", delete_media)]:
        monkeypatch.setattr(router.repo, name, fn)
    monkeypatch.setattr(router.case_media, "store", save)
    monkeypatch.setattr(router.case_media, "delete", remove)
    app.dependency_overrides[get_neo4j_session] = lambda: None
    app.dependency_overrides[current_user] = lambda: ADMIN
    yield TestClient(app), store, files
    app.dependency_overrides.clear()


def test_add_replace_and_delete(api):
    c, store, files = api
    r = c.post("/admin/cases/demo-case/media", data={"kind": "finding_sound", "title": "Cough", "trigger": "the doctor asks to hear the cough"},
               files={"file": ("cough.wav", WAV, "audio/wav")})
    assert r.status_code == 201 and r.json()["content_type"] == "audio/wav" and "mode=r" in r.json()["url"]
    mid = r.json()["id"]
    first = store[mid]["file"]
    assert first in files
    # An image where a sound is expected, and HTML pretending to be a PNG, are refused.
    assert c.put(f"/admin/cases/demo-case/media/{mid}/file", files={"file": ("x.png", PNG, "image/png")}).status_code == 422
    assert c.post("/admin/cases/demo-case/media", data={"kind": "finding_image", "title": "X", "trigger": "asked"},
                  files={"file": ("x.png", b"<html>", "image/png")}).status_code == 422
    assert c.post("/admin/cases/demo-case/media", data={"kind": "finding_image", "title": "No trigger"},
                  files={"file": ("x.png", PNG, "image/png")}).status_code == 422
    # Replacing stores a new file and removes the old one.
    assert c.put(f"/admin/cases/demo-case/media/{mid}/file", files={"file": ("c.mp3", MP3, "audio/mpeg")}).status_code == 200
    assert first not in files and store[mid]["file"].endswith(".mp3")
    assert c.patch(f"/admin/cases/demo-case/media/{mid}", json={"title": "Barking cough"}).json()["title"] == "Barking cough"
    assert c.delete(f"/admin/cases/demo-case/media/{mid}").status_code == 204 and not files
    assert c.delete(f"/admin/cases/demo-case/media/{mid}").status_code == 404


def test_a_scan_needs_a_record_and_unknown_case_is_404(api):
    c, _, files = api
    assert c.post("/admin/cases/demo-case/media", data={"kind": "scan", "title": "Letter"},
                  files={"file": ("l.png", PNG, "image/png")}).status_code == 422
    assert c.post("/admin/cases/other/media", data={"kind": "finding_image", "title": "Tongue", "trigger": "asked"},
                  files={"file": ("t.png", PNG, "image/png")}).status_code == 404
    assert not files  # the stored file was removed again


def test_pdf_only_for_record_documents():
    pdf = b"%PDF-1.7\n" + b"x" * 100
    assert case_media.check(pdf, sound=False, document=True) == ("application/pdf", "pdf")
    with pytest.raises(case_media.MediaRejected):
        case_media.check(pdf, sound=False)  # examination images stay images


def test_every_seed_file_can_be_stored():
    """Setup validates all seed files before writing; this runs the same checks."""
    from app.graph.seed.cases_loader import load_cases, seed_media_items
    from app.services import file_store

    for case in load_cases():
        for item in seed_media_items(case):
            data = case_media.seed_file(case.id, item["source_file"]).read_bytes()
            _, ext = case_media.check(data, sound=item["kind"] == "finding_sound", document=item["kind"] == "scan")
            assert file_store.valid_name(case_media.AREA, case_media.file_name(case.id, item["id"], ext))
