"use client";

import Image from "next/image";
import Link from "next/link";
import type { ReactNode } from "react";
import { Field, Logo, useLoad, useTitle } from "./ui";

export function AuthPage({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  useTitle(title);
  return (
    <div className="auth">
      <div className="pitch">
        <Logo light />
        <Image src="/welcome.jpg" width={1284} height={722} alt="Three creators laughing around a microphone" priority sizes="50vw" />
        <div className="big">Content may travel.<span>Credit should follow.</span></div>
        <p>Share what you make, and give your work a source people can check.</p>
      </div>
      <main className="panel"><div className="stack"><div><h1>{title}</h1>{hint && <p className="muted">{hint}</p>}</div>{children}</div></main>
    </div>
  );
}

/** Leaves the site for Google, so it is a plain link. Hidden until Google sign-in is set up on the server. */
export function GoogleButton({ next, label = "Continue with Google", divider }: { next: string; label?: string; divider?: string }) {
  const { data } = useLoad<{ google: boolean }>("auth/options");
  if (!data?.google) return null;
  return (
    <>
      <a className="btn wide google" href={`/api/v1/auth/google/start?${new URLSearchParams({ next })}`}>
        <svg width="20" height="20" viewBox="0 0 48 48" aria-hidden="true">
          <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z" />
          <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z" />
          <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z" />
          <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z" />
        </svg>
        {label}
      </a>
      {divider && <p className="or">{divider}</p>}
    </>
  );
}

/** Asked of everyone who joins, with or without a password. */
export function JoinFields({ wrong, name = "" }: { wrong: Record<string, string>; name?: string }) {
  return (
    <>
      <Field label="Name" error={wrong.display_name}>{(p) => <input {...p} name="display_name" defaultValue={name} autoComplete="name" maxLength={60} required />}</Field>
      <Field label="Username" hint="Lowercase letters, numbers and underscores. This is how people credit you." error={wrong.handle}>{(p) => <input {...p} name="handle" autoComplete="username" autoCapitalize="none" spellCheck={false} minLength={3} maxLength={31} required />}</Field>
      <Field label="Date of birth" hint="You must be 18 or older. We never show this." error={wrong.date_of_birth}>{(p) => <input {...p} name="date_of_birth" type="date" autoComplete="bday" required />}</Field>
    </>
  );
}

export function AcceptTerms() {
  return <label className="check"><input type="checkbox" name="accept_terms" required /><span>I accept the <Link href="/terms" target="_blank">terms</Link> and have read the <Link href="/privacy" target="_blank">privacy notice</Link>.</span></label>;
}

/** Only follow links back into this site. */
export function safeNext(value: string | null) {
  return value && /^\/(?![/\\])/.test(value) ? value : "/";
}

export function linkToken() {
  const hash = new URLSearchParams(location.hash.slice(1));
  return { uid: hash.get("uid") ?? "", token: hash.get("token") ?? "" };
}
