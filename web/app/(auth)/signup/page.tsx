"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { AuthPage, safeNext } from "@/components/auth";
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
      <Field label="Name" error={wrong.display_name}>{(p) => <input {...p} name="display_name" autoComplete="name" maxLength={60} required />}</Field>
      <Field label="Username" hint="Lowercase letters, numbers and underscores. This is how people credit you." error={wrong.handle}>{(p) => <input {...p} name="handle" autoComplete="username" autoCapitalize="none" spellCheck={false} minLength={3} maxLength={31} required />}</Field>
      <Field label="Email" error={wrong.email}>{(p) => <input {...p} name="email" type="email" autoComplete="email" required />}</Field>
      <Field label="Date of birth" hint="You must be 18 or older. We never show this." error={wrong.date_of_birth}>{(p) => <input {...p} name="date_of_birth" type="date" autoComplete="bday" required />}</Field>
      <Field label="Password" hint="At least 10 characters. A short sentence works well." error={wrong.password}>{(p) => <input {...p} name="password" type="password" autoComplete="new-password" minLength={10} required />}</Field>
      <label className="check"><input type="checkbox" name="accept_terms" required /><span>I accept the <Link href="/terms" target="_blank">terms</Link> and have read the <Link href="/privacy" target="_blank">privacy notice</Link>.</span></label>
      {error && !Object.keys(wrong).length && <Note tone="bad" alert>{error.message}</Note>}
      <button className="btn primary wide" disabled={busy}>Create account</button>
      <p className="small">Already have an account? <Link href="/login">Sign in</Link></p>
    </form>
  );
}
