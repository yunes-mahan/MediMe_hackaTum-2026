"use client";

import { useSearchParams } from "next/navigation";
import { ContributeForm } from "@/components/contribute/contribute-form";

/** Prefill from links like /contribute?company=BMW&role=bmw-ml-engineer. */
export function ContributeEntry() {
  const params = useSearchParams();
  const company = params.get("company");
  const role = params.get("role");
  // Remount when the prefill changes, so the form starts from the new values.
  return (
    <ContributeForm
      key={`${company ?? ""}|${role ?? ""}`}
      initialCompany={company}
      initialRole={role}
    />
  );
}
