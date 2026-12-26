"use client";

import Link from "next/link";
import { useState } from "react";
import { PageHead, SignedIn } from "@/components/shell";
import { Loading, Note, PersonLink, Tag, useAction, useLoad } from "@/components/ui";
import { MediaView } from "@/components/media";
import { StaffGate } from "@/components/staff";
import { post } from "@/lib/api";
import type { ClaimBrief, Person, Post } from "@/lib/types";
import { ago, CLAIM_KIND, claimState } from "@/lib/words";

type Queue = {
  claims: (ClaimBrief & { claimant: Person; respondent: Person })[];
  reports: { id: string; reason: string; note: string; created_at: string; post: Post }[];
};

export default function StaffPage() {
  return <SignedIn>{() => <Page />}</SignedIn>;
}

function Page() {
  const [tab, setTab] = useState<"open" | "done" | "safety">("open");
  const { data, error, reload } = useLoad<Queue>(`staff/queue${tab === "done" ? "?done=1" : ""}`);
  const action = useAction();
  if (error?.status === 403) return <StaffGate onOpen={reload} />;
  return (
    <>
      <PageHead title="Review area" hint="Disputes and safety reports. Reviewers only." />
      <div className="stack">
        <Note tone="warn"><strong>Everything here is confidential.</strong> Each decision and each piece of evidence you open is recorded. Step aside if you know anyone involved.</Note>
        <div className="chips" role="group" aria-label="Show">
          <button className="chip" aria-pressed={tab === "open"} onClick={() => setTab("open")}>Open disputes</button>
          <button className="chip" aria-pressed={tab === "safety"} onClick={() => setTab("safety")}>Safety reports{data && data.reports.length > 0 && ` (${data.reports.length})`}</button>
          <button className="chip" aria-pressed={tab === "done"} onClick={() => setTab("done")}>Decided</button>
        </div>
        {!data ? <Loading error={error} /> : tab === "safety" ? (
          <div className="stack">
            {data.reports.map((report) => (
              <article key={report.id} className="card stack">
                <div className="between"><strong>{report.reason.replace("_", " ")}</strong><span className="muted small">{ago(report.created_at)}</span></div>
                {report.note && <p>{report.note}</p>}
                <div className="note"><PersonLink person={report.post.author} />: {report.post.text || "No text"}</div>
                {report.post.media && <MediaView media={report.post.media} title="Reported file" by="" />}
                <div className="row">
                  <button className="btn danger" disabled={action.busy} onClick={() => confirm("Hide this post from everyone?") && action.run(async () => { await post(`staff/reports/${report.id}`, { hide: true }); reload(); })}>Hide post</button>
                  <button className="btn" disabled={action.busy} onClick={() => action.run(async () => { await post(`staff/reports/${report.id}`, { hide: false }); reload(); })}>Leave it up</button>
                </div>
              </article>
            ))}
            {!data.reports.length && <div className="card empty">No safety reports waiting.</div>}
          </div>
        ) : (
          <div className="stack tight">
            {data.claims.map((claim) => {
              const state = claimState(claim);
              return (
                <Link key={claim.ref} className="item" href={`/staff/${claim.ref}`}>
                  <span className="grow"><strong>{claim.title}</strong><br /><span className="muted">{CLAIM_KIND[claim.kind].label} · @{claim.claimant.handle} and @{claim.respondent.handle} · {ago(claim.created_at)}</span></span>
                  {claim.kind === "legal_notice" && <Tag tone="bad">Urgent</Tag>}<Tag tone={state.tone}>{state.label}</Tag>
                </Link>
              );
            })}
            {!data.claims.length && <div className="card empty">Nothing here.</div>}
          </div>
        )}
        {action.error && <Note tone="bad" alert>{action.error.message}</Note>}
      </div>
    </>
  );
}
