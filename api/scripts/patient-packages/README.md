# Importing a MediMe patient package

A package (zip) holds `data/case_HIDDEN.json`, `data/records_index.json`, `txt/`, `pdf/`, `images/` with
`IMAGE_SOURCES.csv`, and `patient_body_regions/`. Unzip it to a scratch folder (outside the repo), write a config
like `brandt.json` (title, triggers, management, practice moments, what the patient remembers of earlier visits),
then, from `api/`:

    uv run python -I scripts/patient-packages/import_package.py <unzipped package> app/graph/seed <config.json>

It writes `seed/cases/<id>.json` and `seed/media/<id>/` (scans: the image, or the rendered PDF page, macOS
`qlmanage`). Records marked post_session become results of this visit (after the call); the hidden anamnesis is
skipped. Then `podman compose up -d --build` loads the new case.

`lung_sound.py out.wav` makes Brandt's lung sound (convert with ffmpeg to mp3, low-pass 1400 Hz).
