"""Turn a MediMe patient package (zip contents) into a seed case + media files.

Usage: python import_patient.py <package dir> <seed dir> <config json>
Writes <seed dir>/cases/<id>.json and <seed dir>/media/<id>/*. Data only; nothing is executed from the package.
"""
import csv
import json
import re
import shutil
import sys
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

pkg, seed_dir, cfg = Path(sys.argv[1]), Path(sys.argv[2]), json.loads(Path(sys.argv[3]).read_text())
REPLACE = [(re.compile(a), b) for a, b in cfg.get("replace", [])]


def fix(text: str) -> str:
    """Renames from the config (e.g. a package family mapped onto an existing patient)."""
    for pattern, new in REPLACE:
        text = pattern.sub(new, text)
    return text


case = json.loads(fix((pkg / "data/case_HIDDEN.json").read_text()))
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


MONO = "/System/Library/Fonts/Menlo.ttc"
SANS_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
SANS = "/System/Library/Fonts/Supplemental/Arial.ttf"


def patch(im: Image.Image, stem: str) -> Image.Image:
    """Repaint lines baked into an image header: [x0, y0, x1, y1, text, size, bg, fg, font(, "right")]."""
    for x0, y0, x1, y1, text, size, bg, fg, font, *align in cfg.get("image_patches", {}).get(stem, []):
        draw = ImageDraw.Draw(im)
        draw.rectangle((x0, y0, x1, y1), fill=bg)
        face = ImageFont.truetype({"mono": MONO, "bold": SANS_BOLD, "regular": SANS}[font], size)
        x = x1 - draw.textlength(text, font=face) if align == ["right"] else x0 + 2
        draw.text((x, y0), text, fill=fg, font=face)
    return im


def save_image(src: Path, name: str, max_side: int = 1100) -> str:
    im = patch(Image.open(src).convert("RGB"), src.stem)
    im.thumbnail((max_side, max_side))
    out = f"{name}.webp"
    im.save(media_dir / out, "WEBP", quality=78, method=6)
    return out


def render_text_pdf(title: str, date_: str, text: str, name: str) -> str:
    """A PDF of a text document, A4 pages (when the package PDF cannot be used, e.g. after renaming)."""
    w, h, margin, per_page = 1240, 1754, 90, 62
    mono, head, sans = ImageFont.truetype(MONO, 19), ImageFont.truetype(SANS_BOLD, 38), ImageFont.truetype(SANS, 19)
    lines = text.splitlines()
    chunks = [lines[i:i + per_page] for i in range(0, max(len(lines), 1), per_page)]
    pages = []
    for n, chunk in enumerate(chunks, 1):
        im = Image.new("RGB", (w, h), "white")
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, w, 18), fill=(17, 120, 110))
        d.text((margin, 50), "MediMe Clinic", fill="black", font=ImageFont.truetype(SANS_BOLD, 26))
        d.text((margin, 84), "Synthetic training record · not a real patient", fill=(110, 110, 110), font=sans)
        who = cfg.get("scan_patient_line", "")
        d.text((w - margin - d.textlength(who, font=sans), 58), who, fill="black", font=sans)
        d.line((margin, 120, w - margin, 120), fill=(210, 210, 210), width=2)
        y = 150
        if n == 1:
            d.text((margin, 150), title, fill="black", font=head)
            d.text((margin, 200), date_, fill=(110, 110, 110), font=sans)
            y = 260
        for line in chunk:
            d.text((margin, y), line, fill=(30, 30, 30), font=mono)
            y += 24
        d.text((w - margin - 80, h - 60), f"Page {n}", fill=(110, 110, 110), font=sans)
        pages.append(im)
    out = f"{name}.pdf"
    pages[0].save(media_dir / out, "PDF", resolution=150, save_all=True, append_images=pages[1:])
    return out


def image_title(stem: str) -> str:
    if stem in cfg.get("image_titles", {}):
        return cfg["image_titles"][stem]
    label = (sources.get(stem) or {}).get("label", "").replace("\n", " ").strip()
    return label or stem.replace("_", " ").strip().capitalize()


def when(iso: str) -> str:
    d = date.fromisoformat(iso)
    return d.strftime("%B %Y") if d.year < 2026 or d.month < 11 else d.strftime("%-d %B %Y")


def body(txt: Path) -> str:
    """The report text without the package's header block (title, access notes)."""
    text = fix(txt.read_text())
    parts = text.split("-" * 92, 1)
    text = parts[1] if len(parts) == 2 else text
    return "\n".join(line.rstrip() for line in text.strip().splitlines())[:12000]


def kind(slug_: str, title: str) -> str:
    s = (slug_ + " " + title).lower()
    if "ecg" in s:
        return "ecg"
    if any(k in s for k in ("x-ray", "xray", "ct ", "ct_", "ct-", "mri", "ultrasound", "radiograph", "panoramic", "retinal", "elastography", "echocardiogram")):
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
# Extra earlier records written for the case (e.g. a past CT), in the same shape as the package index.
extra = [{"access": "on_request", "extra": x, "date": x["date"], "slug": "prior_" + x["id"], "title": x["title"],
          "images": x.get("images", [])} for x in cfg.get("extra_records", [])]
for r in sorted(index + extra, key=lambda r: (r["access"] != "on_request", r["date"], r["slug"])):
    if r["access"] == "hidden":
        continue
    after = r["access"] == "post_session"
    rid = slug(r["slug"].removeprefix("prior_"))
    title = cfg.get("title_replace", {}).get(rid) or re.sub(r"\s*\((\d{4})\)\s*$", "", r["title"])
    content = fix(r["extra"]["content"]) if "extra" in r else body(pkg / r["txt"])
    for old, new in cfg.get("content_replace", {}).get(rid, []):
        assert old in content, (rid, old)
        content = content.replace(old, new, 1)
    rec = {"id": rid, "when": when(r["date"]), "kind": r["extra"]["kind"] if "extra" in r else kind(r["slug"], r["title"]),
           "title": title, "content": content}
    stems = cfg.get("record_images", {}).get(rid, r["images"])
    if rid in cfg.get("drop_images", []):
        stems = []
    if rid in cfg.get("memories", {}):
        rec["patient_memory"] = cfg["memories"][rid]
    if after:
        rec["after_call"] = True
        rec["folder"] = "Results of this visit"
    # Every file of the record: the images (X-ray, CT, ECG ...) and the full PDF report.
    images = []
    for stem in stems:
        item = {"file": save_image(pkg / "images" / f"{stem}.png", f"{rid}-{slug(stem)}", 1600), "title": image_title(stem)}
        if c := credit(stem):
            item["credit"] = c
        images.append(item)
    if cfg.get("scans_from_text") or "extra" in r or rid in cfg.get("text_pdf_records", []):
        pdf = render_text_pdf(title, r["date"], rec["content"], f"{rid}-report")
    else:
        pdf = f"{rid}-report.pdf"
        shutil.copyfile(pkg / r["pdf"], media_dir / pdf)
    report = {"file": pdf, "title": f"{title} (PDF)"}
    rec["attachments"] = images + [report] if rec["kind"] in ("imaging", "ecg") else [report] + images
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
    "id": cid, "seed_version": cfg.get("seed_version", 1), "title": cfg["title"], "language": "en", "specialty": "allgemeinmedizin",
    "tasks": cfg["tasks"], "difficulty": cfg.get("difficulty", 3), "summary": cfg["summary"],
    "student_task": (" ".join(ev["learning_objectives"]))[:800],
    "hint": cfg["hint"], "visit": cfg["visit"], "records": records, "findings": findings,
    "patient": cfg.get("patient") or {
        "name": p["name"], "age": p["age"], "sex": p["sex"], "occupation": cfg["occupation"],
        "emotional_state": case["persona"]["emotional_state"][:300], "health_literacy": cfg["health_literacy"],
        "speech_style": case["persona"]["speech_style"][:300], "background": cfg["background"][:600],
        "speaks_for": None, **cfg.get("voice", {}), **cfg.get("persona_override", {}),
    },
    "languages": cfg["languages"],
    **({"specialty": cfg["specialty"]} if cfg.get("specialty") else {}),
    "chart": [{"kind": "vitals", "title": cfg.get("triage_title", "Triage today"),
               "content": f"BP {v['bp_systolic']}/{v['bp_diastolic']} mmHg, HR {v['heart_rate']}/min, RR {v['resp_rate']}/min, "
                          f"temperature {v['temp_c']} °C, SpO2 {v['spo2']} % on room air. Weight {p['weight_kg']} kg, "
                          f"{'length' if p.get('paediatric') else 'height'} {p['height_cm']} cm."}],
    "facts": facts + cfg.get("extra_facts", []),
    "solution": {
        "diagnosis": f"{dx['presenting']['label']}; underlying: {dx['underlying']['label']}"[:300],
        "differentials": [x[:200] for x in dx.get("excluded", [])][:10],
        "key_facts": critical[:15],
        "management": cfg["management"][:1500],
        "communication_steps": ev["communication_checklist"][:15],
    },
    "checklist_extra": cfg.get("checklist_extra") or [
        {"id": (cid_ := cfg["checklist_ids"].get(c, slug(c)[:40])), "text_en": c[:300], "text_de": c[:300],
         "weight": cfg.get("checklist_weights", {}).get(cid_, 2)}
        for c in extra
    ][:6],
    "simulation": {"voice": cfg["sim_voice"], "speed": cfg.get("speed", 1.0), "disclosure_strictness": "normal",
                   "opening_line": cfg.get("opening_line") or case["persona"]["opening_statement"][:300], "time_limit_minutes": 15,
                   "extra_prompt": cfg.get("extra_prompt"), "avatar": cfg.get("avatar")},
    "scenarios": cfg["scenarios"],
}
(seed_dir / "cases" / f"{cid}.json").write_text(json.dumps(seed, ensure_ascii=False, indent=2) + "\n")
missing = (set(cfg.get("memories", {})) | set(cfg.get("content_replace", {})) | set(cfg.get("record_images", {}))
           | set(cfg.get("drop_images", [])) | set(cfg.get("text_pdf_records", []))) - {r["id"] for r in records}
assert not missing, missing
print(cid, "records", len(records), "(after call", sum(1 for r in records if r.get("after_call")), ") facts", len(facts),
      "findings", len(findings), "checklist", [c["id"] for c in seed["checklist_extra"]])
