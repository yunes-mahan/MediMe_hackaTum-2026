## Decisions

- **Scenarios live in the case seed** and in the graph as
  `(:PatientCase)-[:HAS_SCENARIO]->(:PracticeScenario)`, replaced with the case.
- **Expected points stay server-side**: students get situation and patient
  line; points and pitfalls appear only in the feedback.
- **Strict schema with enums** of the scenario's own points and pitfalls, so
  the model can only tick what exists; the small feedback model is enough.
- **Stateless**: practice answers are not stored (no personal data kept).
