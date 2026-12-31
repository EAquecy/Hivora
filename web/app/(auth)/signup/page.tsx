"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { AcceptTerms, AuthPage, GoogleButton, JoinFields, safeNext } from "@/components/auth";
import { useMe } from "@/components/shell";
import { Field, Note, useAction } from "@/components/ui";
import { post } from "@/lib/api";
import type { Me } from "@/lib/types";

export default function SignupPage() {
  return <AuthPage title="Create account" hint="Share your work and get credited for it."><Suspense><Form /></Suspense></AuthPage>;
}

function Form() {
  const router = useRouter();
  const next = safeNext(useSearchParams().get("next"));
  const { setMe } = useMe();
  const { run, busy, error } = useAction();
  const wrong = error?.fields ?? {};
  return (
    <form className="stack" onSubmit={(e) => {
      e.preventDefault();
      const form = new FormData(e.currentTarget);
      const body = { ...Object.fromEntries(form), accept_terms: form.has("accept_terms") };
      void run(async () => { setMe(await post<Me>("auth/register", body)); router.push(next); });
    }}>
      <GoogleButton next={next} divider="or use your email" />
      <JoinFields wrong={wrong} />
      <Field label="Email" error={wrong.email}>{(p) => <input {...p} name="email" type="email" autoComplete="email" required />}</Field>
      <Field label="Password" hint="At least 10 characters. A short sentence works well." error={wrong.password}>{(p) => <input {...p} name="password" type="password" autoComplete="new-password" minLength={10} required />}</Field>
      <AcceptTerms />
      {error && !Object.keys(wrong).length && <Note tone="bad" alert>{error.message}</Note>}
      <button className="btn primary wide" disabled={busy}>Create account</button>
      <p className="small">Already have an account? <Link href="/login">Sign in</Link></p>
    </form>
  );
}
