"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { use, useState } from "react";
import { PageHead, SignedIn } from "@/components/shell";
import { Loading, Note, TermsPicker, useAction, useLoad } from "@/components/ui";
import { post } from "@/lib/api";
import type { Passport, Terms } from "@/lib/types";

export default function LicencePage({ params }: { params: Promise<{ hcid: string }> }) {
  const { hcid } = use(params);
  const { data, error } = useLoad<Passport>(`works/${hcid}`);
  if (!data) return <Loading error={error} />;
  return <SignedIn>{() => data.is_mine ? <Editor work={data} /> : <Note tone="bad">Only the creator can change these terms.</Note>}</SignedIn>;
}

function Editor({ work }: { work: Passport }) {
  const router = useRouter();
  const [terms, setTerms] = useState<Terms>(work.licence.own);
  const { run, busy, error } = useAction();
  const same = JSON.stringify(terms) === JSON.stringify(work.licence.own);
  return (
    <>
      <PageHead title="Licence settings" hint={`Terms for “${work.title}”`} />
      <div className="cols">
        <form className="card stack" onSubmit={(e) => { e.preventDefault(); void run(async () => { await post(`works/${work.hcid}/licence`, terms); router.push(`/c/${work.hcid}`); }); }}>
          <h2>What may others do with it?</h2>
          <TermsPicker value={terms} onChange={setTerms} />
          <Note>People who already reused this keep the terms they agreed to. New terms apply from now on.</Note>
          {error && <Note tone="bad" alert>{error.message}</Note>}
          <button className="btn primary wide" disabled={busy || same}>Save version {work.licence.number + 1}</button>
          <Link className="btn wide" href={`/c/${work.hcid}`}>Cancel</Link>
        </form>
        <aside className="card stack tight">
          <h2>Good to know</h2>
          <p>You can only give permission for what is yours. If your work is built on someone else’s, your terms cannot be looser than theirs.</p>
          <p>Copyright exceptions in the law still apply.</p>
        </aside>
      </div>
    </>
  );
}
