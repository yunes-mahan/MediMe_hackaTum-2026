## Decisions

- **Hide and redirect, do not delete yet.** Removing the interview code
  touches most of the API and web app; redirects make the product coherent
  now with no risk, and a later cleanup can delete code with the tests as a
  safety net.
- **Temporary redirects** (307), so a later decision about these paths is not
  cached by browsers.
- **Activity actions are unambiguous**: `case.publish` and `case.unpublish`
  instead of `case.published` and `case.draft` (which collided with adding a
  draft).
