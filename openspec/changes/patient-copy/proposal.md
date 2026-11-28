## Why

The app still showed the interview app it was copied from: menu items for
interviews, practice questions, contribute, an interview knowledge admin,
"Interview Prep" in the header and footer. Students and tutors would land on
empty or wrong pages.

## What Changes

- Menu: Patients, Tips (and Reviews for tutors and admins). The interview
  pages (Practice, Live Interview, Progress, History, Contribute, Shared,
  Welcome) and the interview admin tabs (Overview, Questions, Companies,
  Interviewers, Good to know, Graph) are hidden; old links redirect to
  Patients or the Patients admin tab. Their code stays until a cleanup
  change removes it.
- Copy: header, logo, footer, Tips, Start here, video admin, activity log
  labels for patient actions (publish, draft, simulation, role, password).
- The keep-time setting moves to the account page (it was on the interview
  History page).

## Out of scope

- German user interface: case content, feedback and practice already follow
  the case or consultation language; translating the interface itself is a
  separate change.
- Deleting the interview code and API endpoints.

## Impact

Web only (plus one activity action name in the API): nav, admin tabs,
`next.config.ts` redirects, layout copy, tips, videos, activity, account.
