"use client";

import { use, useState } from "react";
import { ClaimFile, Evidence, History } from "@/components/claim";
import { PageHead, SignedIn } from "@/components/shell";
import { StaffGate } from "@/components/staff";
import { Field, Loading, Note, useAction, useLoad } from "@/components/ui";
import { post } from "@/lib/api";
import type { Claim } from "@/lib/types";
import { day } from "@/lib/words";

export default function StaffClaimPage({ params }: { params: Promise<{ ref: string }> }) {
  const { ref } = use(params);
  return <SignedIn>{() => <Page id={ref} />}</SignedIn>;
}

const EFFECT: Record<Claim["kind"], string> = {
  ownership: "Upholding moves the credit to the person who opened this. People who reused the work get 30 days to agree terms.",
  missing_credit: "Upholding adds a reviewed source link to the original.",
  wrong_link: "Upholding removes the link between the two works.",
  legal_notice: "Upholding hides the content. Not upholding shows it again.",
};

function Page({ id }: { id: string }) {
  const { data, error, reload, setData } = useLoad<Claim>(`staff/claims/${id}`);
  const action = useAction();
  const [outcome, setOutcome] = useState<"" | "upheld" | "rejected">("");
  if (error?.status === 403) return <StaffGate onOpen={reload} />;
  if (!data) return <Loading error={error} />;
  const open = data.state === "open" || data.state === "appealed";
  return (
    <>
      <PageHead title={data.state === "appealed" ? "Appeal" : "Case"} hint="Read both sides, then explain your decision." />
      <div className="cols">
        <div className="stack">
          <ClaimFile claim={data} />
          <section className="card stack"><h2>Evidence</h2><Evidence claim={data} />{!data.evidence.length && <p className="muted">Nobody added evidence.</p>}</section>
          {open && (
            <form className="card stack" onSubmit={(e) => {
              e.preventDefault();
              const form = new FormData(e.currentTarget);
              void action.run(async () => setData(await post<Claim>(`staff/claims/${id}/decide`, {
                outcome, reasoning: form.get("reasoning"), bad_faith: form.has("bad_faith"), evidence_reviewed: form.has("evidence_reviewed"),
              })));
            }}>
              <h2>{data.state === "appealed" ? "Final decision" : "Decision"}</h2>
              {data.waiting_reply && <Note tone="warn">The other person can reply until {day(data.respond_by)}. You can decide after they reply or that time passes.</Note>}
              {data.kind === "legal_notice" && !data.hidden && <button type="button" className="btn danger" disabled={action.busy} onClick={() => confirm("Hide this content now, while the case is heard?") && action.run(async () => setData(await post<Claim>(`staff/claims/${id}/hide`)))}>Hide the content now</button>}
              {data.hidden && <Note tone="warn">The content is hidden for now.</Note>}
              <p className="muted">{EFFECT[data.kind]}</p>
              <fieldset className="stack tight">
                <legend className="sr">Outcome</legend>
                <label className="option"><input type="radio" name="outcome" required checked={outcome === "upheld"} onChange={() => setOutcome("upheld")} /><span><strong>Uphold</strong><span>@{data.claimant.handle} is right</span></span></label>
                <label className="option"><input type="radio" name="outcome" required checked={outcome === "rejected"} onChange={() => setOutcome("rejected")} /><span><strong>Do not uphold</strong><span>Nothing changes for @{data.respondent.handle}</span></span></label>
              </fieldset>
              <Field label="Reasons" hint="Both people will read this. Do not reveal private evidence.">{(p) => <textarea {...p} name="reasoning" minLength={20} maxLength={3000} required />}</Field>
              {outcome === "rejected" && (
                <>
                  {data.kind === "ownership" && <label className="check"><input type="checkbox" name="evidence_reviewed" /><span>I checked the creator’s own evidence and it supports them. Show “Evidence reviewed” on the passport.</span></label>}
                  <label className="check"><input type="checkbox" name="bad_faith" /><span>This dispute was made in bad faith. Two of these stop a person from opening more.</span></label>
                </>
              )}
              {action.error && <Note tone="bad" alert>{action.error.message}</Note>}
              <button className="btn primary" disabled={action.busy || !outcome}>Record decision</button>
            </form>
          )}
        </div>
        <aside className="stack"><History claim={data} /></aside>
      </div>
    </>
  );
}
