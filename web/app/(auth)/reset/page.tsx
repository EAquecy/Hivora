"use client";

import Link from "next/link";
import { useState } from "react";
import { AuthPage, linkToken } from "@/components/auth";
import { Field, Note, useAction } from "@/components/ui";
import { post } from "@/lib/api";

export default function ResetPage() {
  const { run, busy, error } = useAction();
  const [done, setDone] = useState(false);
  return (
    <AuthPage title="Choose a new password">
      {done ? <><Note tone="good">Your password is changed. Other devices were signed out.</Note><Link className="btn primary wide" href="/login">Sign in</Link></> : (
        <form className="stack" onSubmit={(e) => { e.preventDefault(); const password = new FormData(e.currentTarget).get("password"); void run(async () => { await post("auth/reset", { ...linkToken(), password }); setDone(true); }); }}>
          <Field label="New password" hint="At least 10 characters.">{(p) => <input {...p} name="password" type="password" autoComplete="new-password" minLength={10} required />}</Field>
          {error && <Note tone="bad" alert>{error.message} <Link href="/forgot">Get a new link</Link></Note>}
          <button className="btn primary wide" disabled={busy}>Save password</button>
        </form>
      )}
    </AuthPage>
  );
}
