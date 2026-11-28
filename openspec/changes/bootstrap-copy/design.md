## Decisions

- **`git archive HEAD`, not a folder copy.** Takes only committed files, so
  local `.env`, Key Vault-related local files, build output and dependencies
  cannot leak into the new project.
- **Keep the main specs.** The code is the same as the interview app, so its
  specs are still true. Each later change modifies the spec it affects.
- **Drop the old changes.** They describe Azure-specific work in progress
  (certificate auth, deployment) that does not apply here.
- **Keep `docs/`** for now; `local-runtime` and `local-accounts` replace the
  Azure documents (`deploy.md`, `secrets.md`, `auth-setup.md`).
