"use client";

import Link from "next/link";
import { useState } from "react";
import { AuthPage, linkToken } from "@/components/auth";
import { useMe } from "@/components/shell";
import { Note, useAction } from "@/components/ui";
import { post } from "@/lib/api";

// A button, not an automatic call, because mail scanners open links and would use the token up.
export default function VerifyPage() {
  const { refresh } = useMe();
  const { run, busy, error } = useAction();
  const [done, setDone] = useState(false);
  return (
    <AuthPage title="Confirm your email">
      {done ? <><Note tone="good">Your email is confirmed. You can post now.</Note><Link className="btn primary wide" href="/">Start</Link></> : (
        <>
          {error && <Note tone="bad" alert>{error.message}</Note>}
          <button className="btn primary wide" disabled={busy} onClick={() => run(async () => { await post("auth/verify", linkToken()); await refresh(); setDone(true); })}>Confirm my email</button>
        </>
      )}
    </AuthPage>
  );
}
