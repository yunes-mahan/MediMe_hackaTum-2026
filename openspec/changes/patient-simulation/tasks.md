## 1. Backend

- [x] 1.1 `services/patient_prompt.py` (persona, language, disclosure markers, strictness, relatives)
- [x] 1.2 Patient sessions: repository and router (start, info, token)
- [x] 1.3 Admin: list, full case, prompt preview, simulation settings, status
- [x] 1.4 Tests: no solution in any seed prompt, language rules, endpoints

## 2. Frontend

- [x] 2.1 Start a call from the chart (language, proficiency hint)
- [x] 2.2 Call page reusing the call view and hook
- [x] 2.3 Admin Patients tab: settings, publish, prompt preview, facts, solution, checklist
- [x] 2.4 Build and lint pass

## 3. Verify

- [x] 3.1 Containers: start a call; without key a clear message; admin settings saved
- [ ] 3.2 With the real key: a voice call (user)
- [ ] 3.3 User tests; then commit
