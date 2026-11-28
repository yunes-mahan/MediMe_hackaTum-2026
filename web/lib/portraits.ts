/**
 * Illustrated portraits of the seed patients (web/public/patients/, prompts in
 * docs/patient-images.md). Patients without one show their initials.
 */
const PORTRAITS = new Set([
  "berger-brustenge",
  "brandt-copd-smoker",
  "carter-thunderclap-headache",
  "demir-pseudokrupp",
  "hoffmann-cholezystektomie",
  "krause-diabetes-lebensstil",
  "lang-befund-mammakarzinom",
  "okafor-epilepsy-medication",
  "weber-depression",
  "yilmaz-oral-thrush",
]);

export function portraitUrl(caseId: string): string | null {
  return PORTRAITS.has(caseId) ? `/patients/${caseId}.webp` : null;
}
