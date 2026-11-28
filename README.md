# MediMe (patient-prep)

Communication training for medical students: talk to AI patients by voice or
text, as a doctor would, and get feedback. German and English.

Runs fully local: Neo4j, API and web in containers (podman compose), OpenAI
API for the models. Changes are planned as OpenSpec changes (`openspec list`).

## Start

```bash
cp api/.env.example api/.env    # then set the secrets in it
podman compose up --build -d
open http://localhost:3000
```

Details: `docs/containers.md`. Models: `docs/ai-models.md`.

## Structure

- `api/`: FastAPI backend (Neo4j graph)
- `web/`: Next.js frontend
- `openspec/`: changes and specs
- `docs/`: notes
