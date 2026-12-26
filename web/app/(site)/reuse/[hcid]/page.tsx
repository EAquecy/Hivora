"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, use, useState } from "react";
import { Composer } from "@/components/composer";
import { PageHead, SignedIn } from "@/components/shell";
import { Field, Loading, Note, Tag, useAction, useLoad } from "@/components/ui";
import { WorkItem } from "@/components/works";
import { post } from "@/lib/api";
import type { Purpose, ReuseCheck } from "@/lib/types";
import { at, PURPOSE } from "@/lib/words";

export default function Reuse({ params }: { params: Promise<{ hcid: string }> }) {
  const { hcid } = use(params);
  return <Suspense fallback={<Loading />}><SignedIn>{() => <Page hcid={hcid} />}</SignedIn></Suspense>;
}

function Page({ hcid }: { hcid: string }) {
  const given = useSearchParams().get("purpose") as Purpose | null;
  const [purpose, setPurpose] = useState<Purpose>(given && given in PURPOSE ? given : "personal");
  const choose = (next: Purpose) => {
    setPurpose(next);
    history.replaceState(null, "", `/reuse/${hcid}?purpose=${next}`);
  };
  const { data, error, reload } = useLoad<ReuseCheck>(`works/${hcid}/reuse?purpose=${purpose}`);
  const source = data?.items[0].work;
  return (
    <>
      <PageHead title="Reuse with credit" hint="Use someone’s work and keep the link to where it came from." />
      <div className="cols">
        <div className="stack">
          <fieldset className="card stack tight">
            <legend className="sr">How will you use it?</legend>
            <h2>How will you use it?</h2>
            {(Object.keys(PURPOSE) as Purpose[]).map((key) => (
              <label key={key} className="option">
                <input type="radio" name="purpose" checked={purpose === key} onChange={() => choose(key)} />
                <span><strong>{PURPOSE[key].label}</strong><span>{PURPOSE[key].hint}</span></span>
              </label>
            ))}
          </fieldset>
          {!data ? <Loading error={error} /> : (
            <>
              <Permission check={data} hcid={hcid} purpose={purpose} reload={reload} />
              {data.allowed && <Composer key={purpose} reuse={{ source: source!, purpose, limits: data.limits }} />}
            </>
          )}
        </div>
        <aside className="stack">
          {source && <section className="stack tight"><h2>The source</h2><WorkItem work={source} showStatus /></section>}
          <section className="card stack tight">
            <h2>Everyone in the chain counts</h2>
            <p>If this work was made from another work, that creator’s terms apply too. We check each one for you.</p>
          </section>
        </aside>
      </div>
    </>
  );
}

function Permission({ check, hcid, purpose, reload }: { check: ReuseCheck; hcid: string; purpose: Purpose; reload: () => void }) {
  const { run, busy, error } = useAction();
  const [message, setMessage] = useState("");
  const toAsk = check.items.filter((i) => i.answer === "ask" && (!i.request || i.request.state === "declined"));
  const disputed = check.items.filter((i) => i.work.claim_status === "disputed");
  const label = (item: ReuseCheck["items"][number]) => {
    if (item.answer === "own") return <Tag tone="good">Your work</Tag>;
    if (item.answer === "no") return <Tag tone="bad">Not allowed</Tag>;
    if (item.answer === "yes") return <Tag tone="good">Allowed</Tag>;
    return { pending: <Tag tone="warn">Waiting for an answer</Tag>, approved: <Tag tone="good">Approved</Tag>, declined: <Tag tone="bad">Declined</Tag> }[item.request?.state as "pending"] ?? <Tag tone="warn">Ask first</Tag>;
  };
  return (
    <section className="card stack">
      <h2>{check.allowed ? "You can use this" : check.refused ? "You cannot use this" : "You need permission first"}</h2>
      <ul className="stack tight">
        {check.items.map((item) => (
          <li key={item.work.hcid} className="between">
            <span><Link href={`/c/${item.work.hcid}`}>“{item.work.title}”</Link> <span className="muted">by {at(item.holder)}</span>
              {item.request?.reply && <span className="small muted"><br />They said: “{item.request.reply}”</span>}
            </span>
            {label(item)}
          </li>
        ))}
      </ul>
      {disputed.length > 0 && <Note tone="warn">Someone else says they made {disputed.map((i) => `“${i.work.title}”`).join(" and ")}. If the credit changes, you will get time to agree terms with the right creator.</Note>}
      {check.refused && <p>{purpose === "personal" ? "The creator does not allow reuse." : "Try a different use, or choose another work."}</p>}
      {!check.allowed && !check.refused && toAsk.length > 0 && (
        <form className="stack" onSubmit={(e) => { e.preventDefault(); void run(async () => { await post(`works/${hcid}/request`, { purpose, message }); reload(); }); }}>
          <Field label="Tell them what you are making" hint="Say where it will appear, for how long, and what you offer. Payment is not handled here yet, so agree it directly.">
            {(p) => <textarea {...p} value={message} onChange={(e) => setMessage(e.target.value)} maxLength={1000} required />}
          </Field>
          {error && <Note tone="bad" alert>{error.message}</Note>}
          <button className="btn primary" disabled={busy}>Ask {toAsk.map((i) => at(i.holder)).join(" and ")}</button>
        </form>
      )}
      {!check.allowed && !check.refused && toAsk.length === 0 && <Note>We will notify you when they answer. One approval covers one published work.</Note>}
    </section>
  );
}
