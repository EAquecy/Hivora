"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import type { Claim } from "@/lib/types";
import { ago, CLAIM_KIND, claimState, day, HISTORY } from "@/lib/words";
import { PersonLink, Tag } from "./ui";
import { WorkItem } from "./works";

const RESULT = { upheld: "The dispute was upheld", rejected: "The dispute was not upheld", "": "" };

/** The case as both sides and reviewers read it. */
export function ClaimFile({ claim, children }: { claim: Claim; children?: ReactNode }) {
  const state = claimState(claim);
  return (
    <div className="card stack">
      <div className="between">
        <div><h2>{CLAIM_KIND[claim.kind].label}</h2><p className="small muted"><span className="code">{claim.ref}</span> · opened {day(claim.created_at)}</p></div>
        <Tag tone={state.tone}>{state.label}</Tag>
      </div>
      {claim.work && <WorkItem work={claim.work} showStatus />}
      {claim.post && <Link href={`/p/${claim.post}`}>View the post</Link>}
      {claim.source && <div className="stack tight"><h3>{claim.kind === "wrong_link" ? "The source in question" : "Should credit"}</h3><WorkItem work={claim.source} showStatus /></div>}
      <Said title="Statement" by={<PersonLink person={claim.claimant} />}>{claim.statement}</Said>
      {claim.response ? <Said title="Reply" by={<PersonLink person={claim.respondent} />}>{claim.response}</Said>
        : claim.state === "open" && <p className="muted"><PersonLink person={claim.respondent} /> can reply until {day(claim.respond_by)}.</p>}
      {claim.reasoning && <Said title={`Decision: ${RESULT[claim.first_outcome]}`} by="Reviewer">{claim.reasoning}</Said>}
      {claim.appeal_statement && <Said title="Appeal" by={<PersonLink person={claim.first_outcome === "rejected" ? claim.claimant : claim.respondent} />}>{claim.appeal_statement}</Said>}
      {claim.appeal_reasoning && <Said title={`Final decision: ${RESULT[claim.appeal_outcome]}`} by="A second reviewer">{claim.appeal_reasoning}</Said>}
      {children}
    </div>
  );
}

function Said({ title, by, children }: { title: string; by: ReactNode; children: ReactNode }) {
  return <section className="stack tight" style={{ borderTop: "1px solid var(--border)", paddingTop: 14 }}><h3>{title} <span className="muted small">· {by}</span></h3><p className="pre">{children}</p></section>;
}

export function Evidence({ claim }: { claim: Claim }) {
  return (
    <ul className="stack tight">
      {claim.evidence.map((item) => (
        <li key={item.id} className="item">
          <span className="grow"><strong>{item.note}</strong><br /><span className="muted">{item.mine ? "Added by you" : <PersonLink person={item.by} />} · {ago(item.created_at)}</span>
            {item.url && <><br /><a href={item.url} rel="noopener noreferrer nofollow" target="_blank">{item.url}</a></>}</span>
          {item.file_name && <a className="btn slim" href={`/api/v1/evidence/${item.id}`}>Download</a>}
        </li>
      ))}
    </ul>
  );
}

export function History({ claim }: { claim: Claim }) {
  return (
    <section className="card">
      <h2 style={{ marginBottom: 10 }}>Case history</h2>
      <ol className="stack tight small">
        {claim.history.map((item, i) => <li key={i}><strong>{item.by.name}</strong> {HISTORY[item.action] ?? item.action}<br /><span className="muted">{new Date(item.at).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" })}</span></li>)}
      </ol>
    </section>
  );
}
