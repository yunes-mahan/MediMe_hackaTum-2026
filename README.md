# patient-prep

Communication training for medical students: talk to AI patients by voice or
text, as a doctor would, and get feedback. German and English.

Started as a copy of the interview-prep app; it is being converted step by
step (see `openspec list`). Runs fully local: Neo4j, API and web in containers
(podman compose), OpenAI API for the models.

## Structure

- `api/`: FastAPI backend (Neo4j graph of specialties, patient cases, facts)
- `web/`: Next.js frontend
- `openspec/`: changes and specs
- `docs/`: notes (some still describe the Azure setup of the original app)
