## Why

Medical students need a safe place to practise talking to patients. The
interview-prep app already does almost everything needed (live voice call,
practice with feedback, shared feedback, videos, admin). Starting from a copy
saves weeks; the original project must stay untouched.

## What Changes

- Copy the committed files of `/Users/yu.mahan/dev/interview-prep` (HEAD) into
  `/Users/yu.mahan/patient-prep`. No `.git` history, no `.env`, no secrets, no
  `node_modules`, no `CLAUDE.md`.
- Leave out `infra/` (Terraform for Azure) and the interview app's OpenSpec
  changes (in progress and archived). Its main specs stay as the baseline that
  later changes rewrite.
- New `openspec/config.yaml` with the patient-training context.
- New README; fresh git repository (no commit until the user has checked it).

## Out of scope

Any code change. The copy still needs Azure to run; local runtime, accounts,
the patient graph and all prompts follow in their own changes:
`local-runtime`, `local-accounts`, `patient-case-graph`, `patient-simulation`,
`case-feedback-progress`, `practice-scenarios`, `add-patient`,
`share-with-tutor`, `patient-copy`.

## Impact

New folder only. Nothing in `interview-prep` is changed.
