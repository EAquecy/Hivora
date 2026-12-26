"use client";

import Link from "next/link";
import { use, type ReactNode } from "react";
import { PageHead } from "@/components/shell";
import { Loading, Tag, useLoad } from "@/components/ui";
import type { Work } from "@/lib/types";
import { at } from "@/lib/words";
import { StatusTag } from "@/components/works";

type Lineage = { works: Work[]; links: { source: string; derivative: string; status: "declared" | "reviewed" }[] };

export default function LineagePage({ params }: { params: Promise<{ hcid: string }> }) {
  const hcid = use(params).hcid.toUpperCase();
  const { data, error } = useLoad<Lineage>(`works/${hcid}/lineage`);
  if (!data) return <Loading error={error} />;
  const works = new Map(data.works.map((w) => [w.hcid, w]));
  const roots = data.works.filter((w) => !data.links.some((l) => l.derivative === w.hcid));

  const branch = (id: string, link?: "declared" | "reviewed"): ReactNode => {
    const work = works.get(id)!;
    const children = data.links.filter((l) => l.source === id && works.has(l.derivative));
    return (
      <li key={id}>
        <Link className={`item${id === hcid ? " here" : ""}`} href={`/c/${id}`} aria-current={id === hcid ? "true" : undefined}>
          <span className="grow"><strong>{work.title}</strong><br /><span className="muted">{at(work.creator)}{link ? "" : " · Original"}{!work.available && " · No longer available"}</span></span>
          {work.claim_status !== "unverified" && <StatusTag status={work.claim_status} />}
          {link && <Tag tone={link === "reviewed" ? "good" : "neutral"}>{link === "reviewed" ? "Reviewed link" : "Declared link"}</Tag>}
        </Link>
        {children.length > 0 && <ul>{children.map((l) => branch(l.derivative, l.status))}</ul>}
      </li>
    );
  };
  return (
    <>
      <PageHead title="Content lineage" hint="Where a work came from, and what was made from it." />
      <div className="cols">
        <section className="card tree">
          <h2 style={{ marginBottom: 14 }}>{works.get(hcid)?.title}</h2>
          <ul style={{ margin: 0, padding: 0, border: 0 }}>{roots.map((root) => branch(root.hcid))}</ul>
        </section>
        <aside className="stack">
          <section className="card stack tight">
            <h2>What the links mean</h2>
            <p><strong>Declared:</strong> the person who made it named this source.</p>
            <p><strong>Reviewed:</strong> a reviewer checked the connection after a dispute.</p>
          </section>
          <Link className="btn" href={`/c/${hcid}`}>Back to the passport</Link>
          <Link className="btn" href={`/dispute?work=${hcid}&kind=wrong_link`}>Report a wrong link</Link>
        </aside>
      </div>
    </>
  );
}
