"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { AuthForm } from "@/components/auth/auth-form";
import { Field, TextInput } from "@/components/form/fields";

export default function LoginPage() {
  return (
    <Suspense fallback={null}>
      <Login />
    </Suspense>
  );
}

/** Only paths inside the app, never another site. */
function safeNext(next: string | null): string {
  return next && next.startsWith("/") && !next.startsWith("//") ? next : "/";
}

function Login() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const next = safeNext(useSearchParams().get("next"));
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const login = useMutation({
    mutationFn: () => api.login(email.trim(), password),
    onSuccess: (user) => {
      queryClient.setQueryData(["me"], user);
      router.replace(next);
    },
  });

  return (
    <AuthForm
      illustrated
      title="Sign in"
      submit="Sign in"
      pending={login.isPending}
      error={login.error}
      onSubmit={() => login.mutate()}
      footer={
        <>
          No account yet? <Link href="/register" className="font-medium text-foreground underline">Register</Link>
          <p className="mt-2">Forgot your password? Ask an admin for a one-time password.</p>
        </>
      }
    >
      <Field label="Email">
        {(id, invalid) => (
          <TextInput id={id} invalid={invalid} type="email" value={email} onChange={setEmail} autoComplete="email" required />
        )}
      </Field>
      <Field label="Password">
        {(id, invalid) => (
          <TextInput id={id} invalid={invalid} type="password" value={password} onChange={setPassword} autoComplete="current-password" required />
        )}
      </Field>
    </AuthForm>
  );
}
