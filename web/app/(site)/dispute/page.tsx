"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { PageHead, SignedIn } from "@/components/shell";
import { Field, Loading, Note, useAction, useLoad } from "@/components/ui";
import { WorkItem } from "@/components/works";
import { post } from "@/lib/api";
import type { Claim, ClaimKind, Passport, Post, Rights } from "@/lib/types";
import { CLAIM_KIND } from "@/lib/words";

export default function DisputePage() {
  return <Suspense fallback={<Loading />}><SignedIn>{() => <Page />}</SignedIn></Suspense>;
}

function Page() {
  const query = useSearchParams();
  const router = useRouter();
  const postId = query.get("post");
  const about = useLoad<Post>(postId ? `posts/${postId}` : null);
  const hcid = query.get("work") ?? about.data?.credit?.passport?.hcid ?? null;
  const work = useLoad<Passport>(hcid ? `works/${hcid}` : null);
  const mine = useLoad<Rights>("rights");
  const [kind, setKind] = useState<ClaimKind | null>(query.get("kind") as ClaimKind | null);
  const [source, setSource] = useState("");
  const [statement, setStatement] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const { run, busy, error } = useAction();
  if (!postId && !hcid) return <Note>Open a post or a passport first, then choose “Something is wrong”.</Note>;
  if ((postId && !about.data) || (hcid && !work.data) || !mine.data) return <Loading error={about.error ?? work.error ?? mine.error} />;

  const record = work.data;
  const kinds = (Object.keys(CLAIM_KIND) as ClaimKind[]).filter((k) =>
    k === "ownership" ? record : k === "wrong_link" ? Boolean(record?.sources.length) : k === "missing_credit" ? !record?.is_mine : true);
  const choices = kind === "missing_credit" ? mine.data.works.filter((w) => w.hcid !== hcid) : kind === "wrong_link" ? record?.sources ?? [] : [];
  const needsSource = kind === "missing_credit" || kind === "wrong_link";
  return (
    <>
      <PageHead title="Report a credit problem" hint="A person reviews every case and hears both sides." />
      <div className="cols">
        <form className="card stack" onSubmit={(e) => {
          e.preventDefault();
          void run(async () => {
            const claim = await post<Claim>("claims", { kind, work: hcid, post: hcid ? null : postId, source: source || null, statement, confirm: confirmed });
            router.push(`/claims/${claim.ref}`);
          });
        }}>
          <fieldset className="stack tight">
            <legend>What is wrong?</legend>
            {kinds.map((key) => (
              <label key={key} className="option">
                <input type="radio" name="kind" required checked={kind === key} onChange={() => { setKind(key); setSource(""); }} />
                <span><strong>{CLAIM_KIND[key].label}</strong><span>{CLAIM_KIND[key].hint}</span></span>
              </label>
            ))}
          </fieldset>
          {needsSource && (choices.length ? (
            <Field label={kind === "missing_credit" ? "Which of your works is in it?" : "Which source is wrong?"} error={error?.fields.source}>
              {(p) => <select {...p} required value={source} onChange={(e) => setSource(e.target.value)}><option value="" disabled>Choose one</option>{choices.map((w) => <option key={w.hcid} value={w.hcid}>{w.title}</option>)}</select>}
            </Field>
          ) : <Note tone="warn">Register your original first, so there is a passport to credit. If this exact file is already registered by someone else, choose “I made this” on that passport.</Note>)}
          <Field label="What happened?" error={error?.fields.statement} hint="The other person will see this. Say when and where you made or first posted the work. You can add private evidence next.">
            {(p) => <textarea {...p} value={statement} onChange={(e) => setStatement(e.target.value)} minLength={20} maxLength={3000} required />}
          </Field>
          <label className="check"><input type="checkbox" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} /><span>This is true to the best of my knowledge. I understand that false reports can cost me the right to open disputes.</span></label>
          {error && <Note tone="bad" alert>{error.message}</Note>}
          <button className="btn primary wide" disabled={busy || !confirmed || !kind || (needsSource && !source)}>Open dispute</button>
        </form>
        <aside className="stack">
          {record && <section className="stack tight"><h2>About</h2><WorkItem work={record} showStatus /></section>}
          {!record && about.data && <section className="card stack tight"><h2>About this post</h2><p className="pre">{about.data.text || "A post without text"}</p><p>By {about.data.author.name}</p></section>}
          <section className="card stack tight">
            <h2>What happens next</h2>
            <p>The other person gets time to reply. Then a reviewer decides and explains why. Whoever disagrees can appeal once, to a different reviewer.</p>
            <p>During a credit dispute the work stays up with a “Disputed” label. Only a legal notice can hide it.</p>
          </section>
        </aside>
      </div>
    </>
  );
}
