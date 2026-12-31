"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { AcceptTerms, AuthPage, JoinFields, safeNext } from "@/components/auth";
import { useMe } from "@/components/shell";
import { Field, Note, useAction, useLoad } from "@/components/ui";
import { post } from "@/lib/api";
import { BRAND } from "@/lib/brand";
import type { Me } from "@/lib/types";

type Pending = { email: string; name: string; next: string; has_account: boolean };

/** The last step for someone Google has vouched for who has not signed in here with Google before. */
export default function GooglePage() {
  const router = useRouter();
  const { setMe } = useMe();
  const { data, error: missing } = useLoad<Pending>("auth/google/pending");
  const { run, busy, error } = useAction();
  if (!data) {
    return (
      <AuthPage title="Continue with Google">
        {missing ? <><Note tone="bad" alert>{missing.message}</Note><Link className="btn primary wide" href="/login">Back to sign in</Link></> : <p role="status">Loading…</p>}
      </AuthPage>
    );
  }
  const send = (path: string, body: unknown) => run(async () => { setMe(await post<Me>(path, body)); router.push(safeNext(data.next)); });
  const wrong = error?.fields ?? {};
  const problem = error && !Object.keys(wrong).length && <Note tone="bad" alert>{error.message}</Note>;
  if (data.has_account) {
    return (
      <AuthPage title="Connect Google" hint={`${data.email} already has a ${BRAND} account.`}>
        <form className="stack" onSubmit={(e) => { e.preventDefault(); void send("auth/google/link", Object.fromEntries(new FormData(e.currentTarget))); }}>
          <p>Enter your {BRAND} password once. After that, you can sign in with Google.</p>
          <Field label={`Your ${BRAND} password`} error={wrong.password}>{(p) => <input {...p} name="password" type="password" autoComplete="current-password" required />}</Field>
          {problem}
          <button className="btn primary wide" disabled={busy}>Connect and sign in</button>
          <p className="small"><Link href="/forgot">Forgot password?</Link></p>
        </form>
      </AuthPage>
    );
  }
  return (
    <AuthPage title="Almost there" hint={`Joining as ${data.email}`}>
      <form className="stack" onSubmit={(e) => {
        e.preventDefault();
        const form = new FormData(e.currentTarget);
        void send("auth/google/join", { ...Object.fromEntries(form), accept_terms: form.has("accept_terms") });
      }}>
        <JoinFields wrong={wrong} name={data.name} />
        <AcceptTerms />
        {problem}
        <button className="btn primary wide" disabled={busy}>Create account</button>
      </form>
    </AuthPage>
  );
}
