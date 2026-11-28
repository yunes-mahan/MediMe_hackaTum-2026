"""Turn a MediMe patient package (zip contents) into a seed case + media files.

Usage: python import_patient.py <package dir> <seed dir> <config json>
Writes <seed dir>/cases/<id>.json and <seed dir>/media/<id>/*. Data only; nothing is executed from the package.
"""
import csv
import json
import re
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

from PIL import Image

pkg, seed_dir, cfg = Path(sys.argv[1]), Path(sys.argv[2]), json.loads(Path(sys.argv[3]).read_text())
case = json.loads((pkg / "data/case_HIDDEN.json").read_text())
index = json.loads((pkg / "data/records_index.json").read_text())
cid = cfg["id"]
media_dir = seed_dir / "media" / cid
media_dir.mkdir(parents=True, exist_ok=True)

sources = {}
with open(pkg / "images/IMAGE_SOURCES.csv", newline="") as f:
    for row in csv.DictReader(f):
        sources[row["image"].removesuffix(".png")] = row


def credit(image: str) -> str | None:
    s = sources.get(image)
    if not s:
        return None
    author = re.split(r"\s{2,}| Author info| \(talk\)|\. When using", s["author"])[0].strip()[:80]
    return f"Image: {author}, {s['license']}, Wikimedia Commons ({s['source_page']})"[:300]


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]


def save_image(src: Path, name: str, max_side: int = 1100) -> str:
    im = Image.open(src).convert("RGB")
    im.thumbnail((max_side, max_side))
    out = f"{name}.webp"
    im.save(media_dir / out, "WEBP", quality=78, method=6)
    return out


def render_pdf(pdf: Path, name: str) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["qlmanage", "-t", "-s", "1400", "-o", tmp, str(pdf)], capture_output=True, check=True)
        return save_image(next(Path(tmp).glob("*.png")), name, 1100)


def when(iso: str) -> str:
    d = date.fromisoformat(iso)
    return d.strftime("%B %Y") if d.year < 2026 or d.month < 11 else d.strftime("%-d %B %Y")


def body(txt: Path) -> str:
    """The report text without the package's header block (title, access notes)."""
    text = txt.read_text()
    parts = text.split("-" * 92, 1)
    text = parts[1] if len(parts) == 2 else text
    return "\n".join(line.rstrip() for line in text.strip().splitlines())[:12000]


def kind(slug_: str, title: str) -> str:
    s = (slug_ + " " + title).lower()
    if "ecg" in s:
        return "ecg"
    if any(k in s for k in ("x-ray", "xray", "ct ", "ct_", "ct-", "mri", "ultrasound", "radiograph", "panoramic", "retinal", "elastography")):
        return "imaging"
    if any(k in s for k in ("letter", "certificate", "note")):
        return "letter"
    if "medication" in s:
        return "medication"
    if any(k in s for k in ("vital", "trend")):
        return "vitals"
    if any(k in s for k in ("history", "examination")):
        return "history"
    return "lab"


records = []
for r in sorted(index, key=lambda r: (r["access"] != "on_request", r["date"], r["slug"])):
    if r["access"] == "hidden":
        continue
    after = r["access"] == "post_session"
    rid = slug(r["slug"].removeprefix("prior_"))
    title = re.sub(r"\s*\((\d{4})\)\s*$", "", r["title"])
    rec = {"id": rid, "when": when(r["date"]), "kind": kind(r["slug"], r["title"]), "title": title,
           "content": body(pkg / r["txt"])}
    if rid in cfg.get("memories", {}):
        rec["patient_memory"] = cfg["memories"][rid]
    if after:
        rec["after_call"] = True
        rec["folder"] = "Results of this visit"
    if r["images"]:
        rec["scan"] = save_image(pkg / "images" / f"{r['images'][0]}.png", f"{rid}-scan")
        if c := credit(r["images"][0]):
            rec["scan_credit"] = c
    else:
        rec["scan"] = render_pdf(pkg / r["pdf"], f"{rid}-scan")
    records.append(rec)

CATEGORY = {
    "Presenting complaint": "symptom", "Systemic symptoms": "symptom", "Pertinent negative": "symptom", "Mouth": "symptom",
    "Past medical history": "history", "Medication": "medication", "Allergies": "allergy", "Family history": "family",
    "Ideas / concerns / expectations": "concern",
}
DISCLOSURE = {"volunteered": "volunteered", "on_direct_question": "on_ask", "misremembers": "on_ask", "reluctant": "after_trust"}
facts = []
for f in case["history_facts"]:
    said = f.get("patient_says") or f["fact"]
    if f["reveal"] == "misremembers":
        text = f'At first you say: "{f.get("first_answer", "")}". Only when the doctor asks again or more precisely: {said}'
    elif f["reveal"] == "reluctant":
        text = f'At first you say: "{f.get("first_answer", "")}". {said}'
        if f.get("unlock"):
            text += f" (You tell this only when: {f['unlock']})"
    else:
        text = said
    category = CATEGORY.get(f["category"], "social")
    if f["id"].startswith("ice_expect"):
        category = "expectation"
    facts.append({"category": category, "text": text[:600], "disclosure": DISCLOSURE[f["reveal"]]})

findings = []
for fd in cfg["findings"]:
    src = pkg / fd["src"]
    out = save_image(src, f"finding-{fd['id']}", 1000)
    item = {"id": fd["id"], "kind": "image", "title": fd["title"], "trigger": fd["trigger"], "file": out}
    if c := credit(Path(fd["src"]).stem):
        item["credit"] = c
    findings.append(item)
for snd in cfg.get("sounds", []):
    findings.append(snd)

dx = case["diagnosis"]
ev = case["evaluation"]
generic = ("Introduces self", "Opens with an open question", "Lets the patient finish", "Summarises")
extra = [c for c in ev["communication_checklist"] if not c.startswith(generic)]
critical = [f["fact"] for f in case["history_facts"] if f.get("importance") == "critical"]
v = case["vitals"]
p = case["patient"]
seed = {
    "id": cid, "seed_version": 1, "title": cfg["title"], "language": "en", "specialty": "allgemeinmedizin",
    "tasks": cfg["tasks"], "difficulty": 3, "summary": cfg["summary"],
    "student_task": (" ".join(ev["learning_objectives"]))[:800],
    "hint": cfg["hint"], "visit": cfg["visit"], "records": records, "findings": findings,
    "patient": {
        "name": p["name"], "age": p["age"], "sex": p["sex"], "occupation": cfg["occupation"],
        "emotional_state": case["persona"]["emotional_state"][:300], "health_literacy": cfg["health_literacy"],
        "speech_style": case["persona"]["speech_style"][:300], "background": cfg["background"][:600],
        "speaks_for": None, **cfg.get("voice", {}), **cfg.get("persona_override", {}),
    },
    "languages": cfg["languages"],
    "chart": [{"kind": "vitals", "title": "Triage today",
               "content": f"BP {v['bp_systolic']}/{v['bp_diastolic']} mmHg, HR {v['heart_rate']}/min, RR {v['resp_rate']}/min, "
                          f"temperature {v['temp_c']} °C, SpO2 {v['spo2']} % on room air. Weight {p['weight_kg']} kg, height {p['height_cm']} cm."}],
    "facts": facts + cfg.get("extra_facts", []),
    "solution": {
        "diagnosis": f"{dx['presenting']['label']}; underlying: {dx['underlying']['label']}"[:300],
        "differentials": [x[:200] for x in dx.get("excluded", [])][:10],
        "key_facts": critical[:15],
        "management": cfg["management"][:1500],
        "communication_steps": ev["communication_checklist"][:15],
    },
    "checklist_extra": [
        {"id": cfg["checklist_ids"].get(c, slug(c)[:40]), "text_en": c[:300], "text_de": c[:300], "weight": 2}
        for c in extra
    ][:6],
    "simulation": {"voice": cfg["sim_voice"], "speed": cfg.get("speed", 1.0), "disclosure_strictness": "normal",
                   "opening_line": case["persona"]["opening_statement"][:300], "time_limit_minutes": 15,
                   "extra_prompt": cfg.get("extra_prompt")},
    "scenarios": cfg["scenarios"],
}
(seed_dir / "cases" / f"{cid}.json").write_text(json.dumps(seed, ensure_ascii=False, indent=2) + "\n")
missing = set(cfg.get("memories", {})) - {r["id"] for r in records}
assert not missing, missing
print(cid, "records", len(records), "(after call", sum(1 for r in records if r.get("after_call")), ") facts", len(facts),
      "findings", len(findings), "checklist", [c["id"] for c in seed["checklist_extra"]])
