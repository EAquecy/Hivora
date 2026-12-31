"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { GoogleButton } from "@/components/auth";
import { PageHead, SignedIn, useMe } from "@/components/shell";
import { Field, Note, useAction, useLoad } from "@/components/ui";
import { api, post } from "@/lib/api";
import type { Me, Person } from "@/lib/types";

export default function SettingsPage() {
  return <SignedIn>{(me) => <Page me={me} />}</SignedIn>;
}

function Page({ me }: { me: Me }) {
  const router = useRouter();
  const { setMe } = useMe();
  return (
    <>
      <PageHead title="Settings" hint="Your profile, privacy and account." />
      <div className="cols">
        <div className="stack">
          <ProfileForm me={me} />
          <PasswordForm me={me} />
          <Blocked />
          <DeleteForm me={me} />
        </div>
        <aside className="stack">
          <button className="btn" onClick={async () => { await post("auth/logout"); setMe(null); router.push("/login"); }}>Sign out</button>
          <section className="card stack tight">
            <h2>What others can see</h2>
            <p>Your name, username, bio, public posts and passports. Your email and date of birth are never shown.</p>
            <p><Link href="/privacy">Privacy notice</Link> · <Link href="/terms">Terms</Link></p>
          </section>
        </aside>
      </div>
    </>
  );
}

function ProfileForm({ me }: { me: Me }) {
  const { setMe } = useMe();
  const { run, busy, error } = useAction();
  const [saved, setSaved] = useState(false);
  return (
    <form className="card stack" onChange={() => setSaved(false)} onSubmit={(e) => {
      e.preventDefault();
      const body = Object.fromEntries(new FormData(e.currentTarget));
      void run(async () => { setMe(await api<Me>("me", { method: "PATCH", body })); setSaved(true); });
    }}>
      <h2>Profile</h2>
      <Field label="Name" error={error?.fields.display_name}>{(p) => <input {...p} name="display_name" defaultValue={me.name} maxLength={60} required />}</Field>
      <Field label="Bio" error={error?.fields.bio}>{(p) => <textarea {...p} name="bio" defaultValue={me.bio} maxLength={200} />}</Field>
      <p className="small muted">Signed in as {me.email}. Your username is @{me.handle}.</p>
      {saved && <Note tone="good">Saved.</Note>}
      {error && <Note tone="bad" alert>{error.message}</Note>}
      <button className="btn primary" disabled={busy}>Save profile</button>
    </form>
  );
}

function PasswordForm({ me }: { me: Me }) {
  const { refresh } = useMe();
  const { run, busy, error } = useAction();
  const [saved, setSaved] = useState(false);
  return (
    <form className="card stack" onSubmit={(e) => {
      e.preventDefault();
      const form = e.currentTarget;
      void run(async () => { await post("me/password", Object.fromEntries(new FormData(form))); form.reset(); setSaved(true); await refresh(); });
    }}>
      <h2>Password</h2>
      {!me.has_password && <p>You sign in with Google. You can add a password as a second way in.</p>}
      {me.has_password && <Field label="Current password" error={error?.fields.current}>{(p) => <input {...p} name="current" type="password" autoComplete="current-password" required />}</Field>}
      <Field label="New password" hint="At least 10 characters. A short sentence works well.">{(p) => <input {...p} name="password" type="password" autoComplete="new-password" minLength={10} required />}</Field>
      {saved && <Note tone="good">Password saved. Other devices were signed out.</Note>}
      {error && !error.fields.current && <Note tone="bad" alert>{error.message}</Note>}
      {Boolean(error?.data.confirm_google) && <GoogleButton next="/settings" label="Confirm with Google" />}
      <button className="btn" disabled={busy}>{me.has_password ? "Change password" : "Add a password"}</button>
    </form>
  );
}

function Blocked() {
  const { data, reload } = useLoad<Person[]>("me/blocks");
  const { run, busy } = useAction();
  if (!data?.length) return null;
  return (
    <section className="card stack tight">
      <h2>Blocked people</h2>
      {data.map((person) => <div key={person.handle} className="between"><span>{person.name} <span className="muted">@{person.handle}</span></span><button className="btn slim" disabled={busy} onClick={() => run(async () => { await api(`people/${person.handle}/block`, { method: "DELETE" }); reload(); })}>Unblock</button></div>)}
    </section>
  );
}

function DeleteForm({ me }: { me: Me }) {
  const router = useRouter();
  const { setMe } = useMe();
  const { run, busy, error } = useAction();
  return (
    <details className="card">
      <summary className="link danger">Delete my account</summary>
      <form className="stack" style={{ marginTop: 14 }} onSubmit={(e) => {
        e.preventDefault();
        const password = new FormData(e.currentTarget).get("password");
        if (confirm("Delete your account for good? This cannot be undone.")) void run(async () => { await api("me", { method: "DELETE", body: { password } }); setMe(null); router.push("/login"); });
      }}>
        <p>We delete your profile, posts, comments and files. Passports others built on stay, with “Deleted creator” in place of your name, so their credit chain still makes sense. Dispute records are kept as long as the law requires.</p>
        {me.has_password && <Field label="Your password" error={error?.fields.password}>{(p) => <input {...p} name="password" type="password" autoComplete="current-password" required />}</Field>}
        {error && !error.fields.password && <Note tone="bad" alert>{error.message}</Note>}
        {Boolean(error?.data.confirm_google) && <GoogleButton next="/settings" label="Confirm with Google" />}
        <button className="btn danger" disabled={busy}>Delete account</button>
      </form>
    </details>
  );
}
