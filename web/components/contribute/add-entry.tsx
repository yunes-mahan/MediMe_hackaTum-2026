"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ContributeForm, type NextStep } from "@/components/contribute/contribute-form";

/**
 * /add?next=practice            add a company (and its role)
 * /add?company=BMW&next=interview  add a role to an existing company
 * After saving, "Continue to practice/interview" returns to where the user was.
 */
export function AddEntry() {
  const params = useSearchParams();
  const company = params.get("company");
  const newName = params.get("name") ?? "";
  const nextParam = params.get("next");
  const next: NextStep | null =
    nextParam === "practice" || nextParam === "interview" ? nextParam : null;
  const back = next ? (company ? `/${next}/${encodeURIComponent(company)}` : `/${next}`) : "/";

  return (
    <>
      <nav className="mb-4 text-sm text-muted-foreground">
        <Link href={back} className="hover:text-foreground">
          &larr; Back
        </Link>
      </nav>
      <h1 className="text-2xl font-bold">{company ? `Add a role at ${company}` : "Add a company"}</h1>
      <p className="mt-2 text-muted-foreground">
        {company
          ? "Tell us the role you are preparing for. You do not need any questions; we can find some for you."
          : "Tell us the company and the role you are preparing for. You do not need any questions; we can find some for you."}
      </p>
      <div className="mt-8">
        <ContributeForm
          key={`${company ?? ""}|${next ?? ""}|${newName}`}
          initialCompany={company}
          initialNewCompanyName={newName}
          initialRole={null}
          variant="setup"
          next={next}
        />
      </div>
    </>
  );
}
