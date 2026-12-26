"use client";

import { use, useState } from "react";
import { ClaimFile, Evidence, History } from "@/components/claim";
import { PageHead, SignedIn } from "@/components/shell";
import { Field, Loading, Note, useAction, useLoad } from "@/components/ui";
import { post } from "@/lib/api";
import type { Claim } from "@/lib/types";
import { plural } from "@/lib/words";

export default function ClaimPage({ params }: { params: Promise<{ ref: string }> }) {
  const { ref } = use(params);
  return <SignedIn>{() => <Page id={ref} />}</SignedIn>;
}

function Page({ id }: { id: string }) {
  const { data, error, setData } = useLoad<Claim>(`claims/${id}`);
  const action = useAction();
  const [text, setText] = useState("");
  if (!data) return <Loading error={error} />;
  const send = (what: string, body?: unknown) => action.run(async () => { setData(await post<Claim>(`claims/${id}/${what}`, body)); setText(""); });
  const writing = data.can_respond ? { what: "respond", label: "Your reply", button: "Send reply" } : data.can_appeal ? { what: "appeal", label: "Why is the decision wrong?", button: "Appeal" } : null;
  return (
    <>
      <PageHead title="Dispute" hint="Both sides see the statements. Evidence stays private." />
      <div className="cols">
        <div className="stack">
          <ClaimFile claim={data}>
            {data.hidden && <Note tone="warn">The content is hidden while this legal notice is reviewed.</Note>}
            {writing && (
              <form className="stack" onSubmit={(e) => { e.preventDefault(); void send(writing.what, { text }); }}>
                <Field label={writing.label} hint={writing.what === "appeal" ? "You can appeal once. A different reviewer reads the case." : "The other person will see this."}>
                  {(p) => <textarea {...p} value={text} onChange={(e) => setText(e.target.value)} minLength={20} maxLength={3000} required />}
                </Field>
                <button className="btn primary" disabled={action.busy}>{writing.button}</button>
              </form>
            )}
            {action.error && <Note tone="bad" alert>{action.error.message}</Note>}
            {data.can_withdraw && <button className="btn danger" disabled={action.busy} onClick={() => confirm("Withdraw this dispute?") && void send("withdraw")}>Withdraw dispute</button>}
          </ClaimFile>
          <section className="card stack">
            <div><h2>Your private evidence</h2><p className="small muted">Only you and the reviewers can open this. Every time a reviewer opens it, that is logged.</p></div>
            <Evidence claim={data} />
            {data.other_evidence > 0 && <p className="muted small">The other person added {plural(data.other_evidence, "item")}. The reviewer will weigh both.</p>}
            {data.can_add_evidence && <AddEvidence id={id} onAdded={setData} />}
          </section>
        </div>
        <aside className="stack">
          <section className="card stack tight">
            <h2>Fair review</h2>
            <p>Opening a dispute changes nothing by itself. A reviewer who knows neither side decides and writes down why.</p>
          </section>
          <History claim={data} />
        </aside>
      </div>
    </>
  );
}

function AddEvidence({ id, onAdded }: { id: string; onAdded: (claim: Claim) => void }) {
  const { run, busy, error } = useAction();
  return (
    <form className="stack" onSubmit={(e) => {
      e.preventDefault();
      const form = e.currentTarget;
      const body = new FormData(form);
      if (!(body.get("file") as File).size) body.delete("file");
      void run(async () => { onAdded(await post<Claim>(`claims/${id}/evidence`, body)); form.reset(); });
    }}>
      <Field label="What does this show?">{(p) => <input {...p} name="note" maxLength={500} required placeholder="For example: the dated project file" />}</Field>
      <Field label="File (optional)" hint="PDF, JPEG, PNG or WebP, up to 10 MB" error={error?.fields.file}>{(p) => <input {...p} name="file" type="file" accept="application/pdf,image/jpeg,image/png,image/webp" />}</Field>
      <Field label="Link (optional)" hint="Use a link for audio, video or an earlier post" error={error?.fields.url}>{(p) => <input {...p} name="url" type="url" placeholder="https://" />}</Field>
      {error && !Object.keys(error.fields).length && <Note tone="bad" alert>{error.message}</Note>}
      <button className="btn" disabled={busy}>Add evidence</button>
    </form>
  );
}
