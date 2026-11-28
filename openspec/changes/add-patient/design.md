## Decisions

- **Same format everywhere.** The model fills a strict JSON schema derived from
  the seed schema; after light cleaning (ranges, slugs, case language present)
  the CaseSeed model validates it. Seeds, drafts and the admin JSON editor use
  one format.
- **Drafts are invisible to students** (`status=draft`, `verified=false`);
  publishing is the admin's check.
- **Web search** uses the Responses API `web_search` tool to collect material
  and the links it actually returned; the material then goes through the same
  extraction. Nothing from the pages is stored except the case and the links.
- **Fictional by instruction and by review**: the prompt replaces identifying
  details; the admin checks before publishing.
- **Anyone signed in may submit**, only `knowledge.edit` may publish or edit,
  `knowledge.delete` may delete.
