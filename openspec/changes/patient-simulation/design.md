## Decisions

- **One prompt, built before the call.** The Realtime session gets the whole
  patient as instructions; there are no function tools, so nothing can lag
  or leak during the call.
- **Disclosure as inline markers** (`[may tell]`, `[when asked]`,
  `[after trust]`) next to each fact, plus one rule block. Listing each fact
  once keeps the prompt short and unambiguous. Strictness (lenient, normal,
  strict) tunes the `[when asked]` rule per case.
- **Language from proficiency.** The consultation language is chosen per call.
  The prompt states the patient's level in that language with concrete
  behaviour (short broken sentences, asking to repeat, words from the native
  language) and which other languages they speak, so a student can switch.
- **No diagnosis in the patient.** The solution node is not read for the
  prompt; a test checks every seed case's prompt contains neither the
  diagnosis nor the management nor the differentials.
- **Sessions reuse the Session label** (kind `patient`) and `POST
  /session/{id}/end` for the transcript. The call view and hook are reused
  with a minimal `CallInfo` and a token function.
