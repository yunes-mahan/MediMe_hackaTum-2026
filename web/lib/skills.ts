/**
 * Duplicate key for skills/technologies; must match skill_key() in
 * api/app/graph/keys.py: ignores case, spaces, '-', '.', '_'.
 * "Azure Open AI" == "Azure OpenAI", "Node.js" == "NodeJS"; "C" != "C#".
 */
export function skillKey(text: string): string {
  return text.toLowerCase().replace(/[\s\-._]+/g, "");
}
