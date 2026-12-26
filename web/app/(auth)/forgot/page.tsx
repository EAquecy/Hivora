"use client";

import Link from "next/link";
import { useState } from "react";
import { AuthPage } from "@/components/auth";
import { Field, Note, useAction } from "@/components/ui";
import { post } from "@/lib/api";

export default function ForgotPage() {
  const { run, busy, error } = useAction();
  const [sent, setSent] = useState(false);
  return (
    <AuthPage title="Forgot password?" hint="We will email you a link to choose a new one.">
      {sent ? <Note tone="good">If that email has an account, a link is on its way. It works for two hours.</Note> : (
        <form className="stack" onSubmit={(e) => { e.preventDefault(); const body = Object.fromEntries(new FormData(e.currentTarget)); void run(async () => { await post("auth/forgot", body); setSent(true); }); }}>
          <Field label="Email">{(p) => <input {...p} name="email" type="email" autoComplete="email" required />}</Field>
          {error && <Note tone="bad" alert>{error.message}</Note>}
          <button className="btn primary wide" disabled={busy}>Send link</button>
        </form>
      )}
      <Link href="/login">Back to sign in</Link>
    </AuthPage>
  );
}
