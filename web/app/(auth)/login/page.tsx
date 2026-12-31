"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { AuthPage, GoogleButton, safeNext } from "@/components/auth";
import { useMe } from "@/components/shell";
import { Field, Note, useAction } from "@/components/ui";
import { post } from "@/lib/api";
import type { Me } from "@/lib/types";

export default function LoginPage() {
  return <AuthPage title="Welcome back" hint="Your creativity deserves recognition."><Suspense><Form /></Suspense></AuthPage>;
}

function Form() {
  const router = useRouter();
  const search = useSearchParams();
  const next = safeNext(search.get("next"));
  const { setMe } = useMe();
  const { run, busy, error } = useAction();
  return (
    <form className="stack" onSubmit={(e) => {
      e.preventDefault();
      const body = Object.fromEntries(new FormData(e.currentTarget));
      void run(async () => { setMe(await post<Me>("auth/login", body)); router.push(next); });
    }}>
      {search.get("google") === "failed" && <Note tone="bad" alert>Google sign-in did not work. Try again, or use your email.</Note>}
      {search.get("google") === "cancelled" && <Note>You left Google before finishing. You can try again below.</Note>}
      <GoogleButton next={next} divider="or use your email" />
      <Field label="Email">{(p) => <input {...p} name="email" type="email" autoComplete="email" required />}</Field>
      <Field label="Password">{(p) => <input {...p} name="password" type="password" autoComplete="current-password" required />}</Field>
      {error && <Note tone="bad" alert>{error.message}</Note>}
      <button className="btn primary wide" disabled={busy}>Sign in</button>
      <Link className="btn wide" href={next === "/" ? "/signup" : `/signup?next=${encodeURIComponent(next)}`}>Create account</Link>
      <p className="small"><Link href="/forgot">Forgot password?</Link></p>
      <p className="small muted"><Link href="/terms">Terms of use</Link> and <Link href="/privacy">privacy notice</Link></p>
    </form>
  );
}
