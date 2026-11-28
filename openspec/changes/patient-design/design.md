## Decisions

- Portraits are static files keyed by case id (`/patients/<id>.webp`), listed
  in `web/lib/portraits.ts`. No API change: a case without a file gets
  initials on a colour derived from its id.
- Style: modern editorial illustration (clean shapes, soft shading, solid
  pastel background), not photos, so nobody mistakes a fictional patient for a
  real person. Prompts and seeds are in `docs/patient-images.md` so
  portraits can be regenerated or added.
- Images are WebP, 512 px portraits and 1344 px illustrations, all under
  100 KB each.
- Fonts: system UI stack (`ui-sans-serif, system-ui, ...`). No network fetch
  at build time, works offline in the container.
- Colours in OKLCH in `globals.css`; dark mode kept.
