## 1. Backend

- [x] 1.1 Pydantic schema for seeds and responses
- [x] 1.2 Repository: upsert case, specialties, tasks, list, chart, full case, random
- [x] 1.3 Seeds: specialties, tasks with checklists, 8 fictional cases
- [x] 1.4 Setup script loads seeds (version-aware, `--reset-cases`)
- [x] 1.5 Router `/cases`; tests (schema, no solution in chart, router)
- [x] 1.6 Integration test against Neo4j

## 2. Frontend

- [x] 2.1 `/cases` page: specialties, task filter, case cards, random case
- [x] 2.2 `/cases/[id]`: chart view (start button comes with patient-simulation)
- [x] 2.3 Nav link; build and lint pass

## 3. Verify

- [x] 3.1 Containers: setup seeds the cases, pages load
- [x] 3.2 `openspec validate patient-case-graph`
- [ ] 3.3 User tests; then commit
