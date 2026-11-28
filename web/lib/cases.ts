import type { CaseSummary, Proficiency } from "@/lib/api";

export const LANGUAGE_NAMES: Record<string, string> = {
  de: "German",
  en: "English",
  tr: "Turkish",
  yo: "Yoruba",
  ar: "Arabic",
  ru: "Russian",
  pl: "Polish",
  uk: "Ukrainian",
  fr: "French",
  it: "Italian",
  es: "Spanish",
};

const PROFICIENCY: Record<Proficiency, string> = { native: "native", fluent: "fluent", basic: "basic", poor: "very little" };

export function languageName(code: string): string {
  return LANGUAGE_NAMES[code] ?? code.toUpperCase();
}

/** "Turkish (native), German (basic)" */
export function spokenLanguages(c: Pick<CaseSummary, "languages">): string {
  return c.languages.map((l) => `${languageName(l.code)} (${PROFICIENCY[l.proficiency]})`).join(", ");
}

const SEX: Record<CaseSummary["patient_sex"], string> = { female: "female", male: "male", diverse: "diverse" };

/** "Klaus Berger, 58, male" */
export function patientLine(c: Pick<CaseSummary, "patient_name" | "patient_age" | "patient_sex">): string {
  return `${c.patient_name}, ${c.patient_age}, ${SEX[c.patient_sex]}`;
}

export const DIFFICULTY = { 1: "Easy", 2: "Medium", 3: "Hard" } as const;
