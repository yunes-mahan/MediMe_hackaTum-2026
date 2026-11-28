## Graph

```
(:Specialty {key, name_de, name_en})
(:CommunicationTask {key, name_de, name_en, framework, description_en})
   -[:HAS_ITEM]->(:ChecklistItem {id, text_en, text_de, weight, position})
(:PatientCase {id, title, language, summary, student_task, difficulty,
               status: published|draft, source: seed|admin|web, verified,
               patient_* (name, age, sex, occupation, emotional_state,
               health_literacy, speech_style, background),
               sim_* (voice, speed, disclosure_strictness, opening_line,
               time_limit_minutes, extra_prompt), seed_version})
   -[:IN_SPECIALTY]->(:Specialty)
   -[:PRACTISES {primary}]->(:CommunicationTask)
   -[:SPEAKS {proficiency: native|fluent|basic|poor}]->(:Language {code})
   -[:HAS_CHART]->(:ChartItem {id, kind, title, content, position})
   -[:HAS_FACT]->(:CaseFact {id, category, text, disclosure, position})
   -[:HAS_SOLUTION]->(:CaseSolution {diagnosis, differentials, key_facts,
                                     management, communication_steps})
   -[:HAS_ITEM]->(:ChecklistItem)   // case-specific additions
```

## Decisions

- **Facts as nodes with a disclosure rule** (`volunteered`, `on_ask`,
  `after_trust`): the prompt builder groups them; the grader checks which
  key facts were elicited. Research: uncontrolled disclosure is the main
  failure of virtual patients (EasyMED).
- **Solution in its own node**, read only by grader and admin endpoints. The
  student chart query and the (later) patient prompt never touch it.
- **Checklist = task template + case additions**, weighted 1-3. Shared
  templates keep grading consistent across specialties; a case adds what is
  specific (e.g. "asks about red flags of headache").
- **Case content in one language** (`language`: de or en), as a real chart
  would be. The patient may speak other languages with a proficiency; the
  session language is chosen in `patient-simulation`.
- **Seeds**: JSON files validated by the Pydantic schema; loaded with MERGE on
  the case id. A case is written only when missing or when its
  `seed_version` is higher than the stored one, so edits made in the app are
  kept until a seed is deliberately changed. `--reset-cases` forces a reload.
- **Fictional only**: every seed case is invented; names are common names,
  no real patient data.
