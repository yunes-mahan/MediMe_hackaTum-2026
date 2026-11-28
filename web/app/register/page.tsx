"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { AuthForm } from "@/components/auth/auth-form";
import { Field, TextInput } from "@/components/form/fields";

type SelfRole = "student" | "tutor";

export default function RegisterPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<SelfRole>("student");
  const register = useMutation({
    mutationFn: () => api.register({ name: name.trim(), email: email.trim(), password, role }),
    onSuccess: (user) => {
      queryClient.setQueryData(["me"], user);
      router.replace("/");
    },
  });

  return (
    <AuthForm
      illustrated
      title="Create your account"
      lead="Practise talking to patients and get feedback. The first account of a new installation becomes admin."
      submit="Create account"
      pending={register.isPending}
      error={register.error}
      onSubmit={() => register.mutate()}
      footer={
        <>
          Already registered? <Link href="/login" className="font-medium text-foreground underline">Sign in</Link>
        </>
      }
    >
      <Field label="Name">
        {(id, invalid) => <TextInput id={id} invalid={invalid} value={name} onChange={setName} maxLength={100} autoComplete="name" required />}
      </Field>
      <Field label="Email">
        {(id, invalid) => (
          <TextInput id={id} invalid={invalid} type="email" value={email} onChange={setEmail} maxLength={254} autoComplete="email" required />
        )}
      </Field>
      <Field label="Password" hint="At least 10 characters">
        {(id, invalid) => (
          <TextInput id={id} invalid={invalid} type="password" value={password} onChange={setPassword} minLength={10} autoComplete="new-password" required />
        )}
      </Field>
      <fieldset>
        <legend className="text-sm font-medium">I am a</legend>
        <div className="mt-2 flex gap-4 text-sm">
          {(["student", "tutor"] as const).map((r) => (
            <label key={r} className="flex items-center gap-2">
              <input type="radio" name="role" value={r} checked={role === r} onChange={() => setRole(r)} />
              {r === "student" ? "Student" : "Tutor or professor"}
            </label>
          ))}
        </div>
      </fieldset>
    </AuthForm>
  );
}
