"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { Empty } from "@/components/bright";
import { PageHead, SignedIn } from "@/components/shell";
import { Field, Loading, Note, PersonLink, Tag, useAction, useLoad } from "@/components/ui";
import { WorkItem } from "@/components/works";
import { api, post } from "@/lib/api";
import type { ClaimBrief, LicenceRequest, ReportedUse, Rights } from "@/lib/types";
import { CLAIM_KIND, claimState, day, PURPOSE } from "@/lib/words";

const TABS = [["works", "Registered works"], ["requests", "Requests"], ["disputes", "Disputes"], ["links", "Reported links"]] as const;

export default function RightsPage() {
  return <Suspense fallback={<Loading />}><SignedIn>{() => <Page />}</SignedIn></Suspense>;
}

function Page() {
  const router = useRouter();
  const tab = useSearchParams().get("tab") ?? "works";
  const { data, error, reload } = useLoad<Rights>("rights");
  const agree = useAction();
  if (!data) return <Loading error={error} />;
  const waiting = data.requests.filter((r) => r.to_me && r.state === "pending").length;
  const open = data.claims.filter((c) => c.state === "open" || c.state === "appealed").length;
  return (
    <>
      <PageHead title="Rights centre" hint="Your registered works, requests and disputes." />
      <div className="cols">
        <div className="stack">
          {data.terms_needed.map((item) => (
            <Note key={item.id} tone="warn">
              <strong>Terms to agree by {day(item.resolve_by)}.</strong>{" "}
              <Link href={`/c/${item.derivative.hcid}`}>“{item.derivative.title}”</Link> by <PersonLink person={item.derivative.creator} /> was made from{" "}
              <Link href={`/c/${item.source.hcid}`}>“{item.source.title}”</Link>, and the credit changed after a review.{" "}
              {item.can_accept
                ? <button className="btn slim" style={{ marginTop: 8 }} disabled={agree.busy} onClick={() => agree.run(async () => { await post(`permissions/${item.id}/accept`); reload(); })}>Let this reuse stay up</button>
                : <>Ask <PersonLink person={item.source.creator} /> to agree, or it will be hidden after that date.</>}
            </Note>
          ))}
          {agree.error && <Note tone="bad" alert>{agree.error.message}</Note>}
          <div className="chips" role="group" aria-label="Show">
            {TABS.map(([key, label]) => (
              <button key={key} className="chip" aria-pressed={tab === key} onClick={() => router.replace(`/rights?tab=${key}`, { scroll: false })}>
                {label}{key === "requests" && waiting > 0 && ` (${waiting})`}{key === "disputes" && open > 0 && ` (${open})`}
              </button>
            ))}
          </div>
          {tab === "works" && <div className="stack tight">{data.works.map((work) => <WorkItem key={work.hcid} work={work} showStatus />)}
            {!data.works.length && <Empty icon="shield" title="Nothing registered yet"><p>Give a photo, sound or video a public passport with your name and terms.</p><Link className="btn primary" href="/create?register=1">Register an original</Link></Empty>}</div>}
          {tab === "requests" && <Requests items={data.requests} reload={reload} />}
          {tab === "disputes" && <Disputes items={data.claims} />}
          {tab === "links" && <Links data={data} reload={reload} />}
        </div>
        <aside className="stack">
          <section className="card stack">
            <h2>Register something new</h2>
            <p>Give a photo, sound or video a public passport.</p>
            <Link className="btn primary" href="/create?register=1">Register original</Link>
          </section>
          <section className="card stack tight">
            <h2>Seen your work uncredited?</h2>
            <p>On this site, open the post and choose “Report a credit problem”. Elsewhere, save the link under Reported links.</p>
          </section>
        </aside>
      </div>
    </>
  );
}

const REQUEST_TAG = { pending: ["warn", "Waiting"], approved: ["good", "Approved"], declined: ["bad", "Declined"] } as const;

function Requests({ items, reload }: { items: LicenceRequest[]; reload: () => void }) {
  if (!items.length) return <Empty icon="comment" tone="video" title="No permission requests yet"><p>When someone asks to use your work, you can approve or decline here.</p></Empty>;
  return <div className="stack tight">{items.map((item) => <Request key={item.id} item={item} reload={reload} />)}</div>;
}

function Request({ item, reload }: { item: LicenceRequest; reload: () => void }) {
  const [reply, setReply] = useState("");
  const { run, busy, error } = useAction();
  const answer = (approve: boolean) => run(async () => { await post(`licence-requests/${item.id}`, { approve, reply }); reload(); });
  const [tone, label] = REQUEST_TAG[item.state];
  return (
    <article className="card stack tight">
      <div className="between">
        <span><strong>{item.to_me ? <><PersonLink person={item.requester} /> wants to use</> : "You asked to use"} <Link href={`/c/${item.work.hcid}`}>“{item.work.title}”</Link></strong>
          <br /><span className="small muted">{PURPOSE[item.purpose].label} · {day(item.created_at)}</span></span>
        <Tag tone={tone}>{label}</Tag>
      </div>
      <p className="pre">{item.message}</p>
      {item.reply && <p className="muted">Reply: {item.reply}</p>}
      {item.used_by && <Link className="small" href={`/c/${item.used_by}`}>See the work this was used for</Link>}
      {!item.to_me && item.state === "approved" && !item.used_by && <Link className="btn primary" href={`/reuse/${item.work.hcid}?purpose=${item.purpose}`}>Make your version</Link>}
      {item.to_me && item.state === "pending" && (
        <>
          <Field label="Reply (optional)" hint="Approving covers one published work, with credit. To negotiate, decline and say what you would accept.">
            {(p) => <input {...p} value={reply} onChange={(e) => setReply(e.target.value)} maxLength={1000} />}
          </Field>
          <div className="row"><button className="btn primary" disabled={busy} onClick={() => answer(true)}>Approve</button><button className="btn danger" disabled={busy} onClick={() => answer(false)}>Decline</button></div>
        </>
      )}
      {error && <Note tone="bad" alert>{error.message}</Note>}
    </article>
  );
}

function Disputes({ items }: { items: ClaimBrief[] }) {
  if (!items.length) return <Empty icon="flag" tone="audio" title="No disputes"><p>If someone questions a credit, both sides are shown here.</p></Empty>;
  return (
    <div className="stack tight">
      {items.map((claim) => {
        const state = claimState(claim);
        return (
          <Link key={claim.ref} className="item" href={`/claims/${claim.ref}`}>
            <span className="grow"><strong>{claim.title}</strong><br /><span className="muted">{CLAIM_KIND[claim.kind].label} · {claim.role === "claimant" ? "opened by you" : "about your work"} · {day(claim.created_at)}</span></span>
            <Tag tone={claim.role === "respondent" && claim.waiting_reply ? "bad" : state.tone}>{claim.role === "respondent" && claim.waiting_reply ? "Reply needed" : state.label}</Tag>
          </Link>
        );
      })}
    </div>
  );
}

function Links({ data, reload }: { data: Rights; reload: () => void }) {
  const { run, busy, error } = useAction();
  return (
    <div className="stack tight">
      {data.works.length > 0 && (
        <form className="card stack" onSubmit={(e) => {
          e.preventDefault();
          const form = e.currentTarget;
          void run(async () => { await post("reported-uses", Object.fromEntries(new FormData(form))); form.reset(); reload(); });
        }}>
          <div><h2>Save a link from another site</h2><p className="small muted">This keeps a private list for you. We do not scan other sites or contact them.</p></div>
          <Field label="Which of your works?">{(p) => <select {...p} name="work">{data.works.map((w) => <option key={w.hcid} value={w.hcid}>{w.title}</option>)}</select>}</Field>
          <Field label="Link" error={error?.fields.url}>{(p) => <input {...p} name="url" type="url" placeholder="https://" required />}</Field>
          <Field label="Note (optional)">{(p) => <input {...p} name="note" maxLength={500} />}</Field>
          {error && !error.fields.url && <Note tone="bad" alert>{error.message}</Note>}
          <button className="btn primary" disabled={busy}>Save link</button>
        </form>
      )}
      {data.reported.map((use) => <Use key={use.id} use={use} reload={reload} />)}
      {!data.works.length && <Empty icon="link" tone="image" title="Register a work first"><p>Then you can keep track of links to it on other sites.</p></Empty>}
    </div>
  );
}

function Use({ use, reload }: { use: ReportedUse; reload: () => void }) {
  const { run, busy } = useAction();
  return (
    <article className="card between">
      <span className="grow"><a href={use.url} rel="noopener noreferrer nofollow" target="_blank">{use.url}</a><br /><span className="small muted">“{use.work.title}” · {day(use.created_at)}{use.note && ` · ${use.note}`}</span></span>
      <select aria-label="Status" value={use.state} disabled={busy} onChange={(e) => run(async () => { await api(`reported-uses/${use.id}`, { method: "PATCH", body: { state: e.target.value } }); reload(); })}>
        <option value="uncredited">Not credited</option><option value="credited">Credited</option><option value="resolved">Resolved</option>
      </select>
    </article>
  );
}
