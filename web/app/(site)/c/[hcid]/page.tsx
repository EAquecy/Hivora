import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { MediaView } from "@/components/media";
import { PageHead } from "@/components/shell";
import { Avatar, CopyButton, Note, PersonLink } from "@/components/ui";
import { Icon } from "@/components/icons";
import { StatusTag, WorkItem } from "@/components/works";
import { BRAND, SITE_URL } from "@/lib/brand";
import { getPassport } from "@/lib/server";
import type { Terms } from "@/lib/types";
import { at, day, KIND, plural, STATUS, TERM_QUESTIONS, termSentence } from "@/lib/words";

type Props = { params: Promise<{ hcid: string }>; searchParams: Promise<{ new?: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const work = await getPassport((await params).hcid);
  if (!work) return { title: `Not found · ${BRAND}` };
  const title = `“${work.title}” by ${at(work.creator)}`;
  const description = `${STATUS[work.claim_status].label}. First registered on ${BRAND} on ${day(work.registered_at)}. See the source, credits and terms.`;
  return { title: `${title} · ${BRAND}`, description, openGraph: { title, description, url: `/c/${work.hcid}`, siteName: BRAND, type: "article" } };
}

export default async function PassportPage({ params, searchParams }: Props) {
  const work = await getPassport((await params).hcid);
  if (!work) notFound();
  const isNew = (await searchParams).new === "1";
  const url = `${SITE_URL}/c/${work.hcid}`;
  const credit = [
    `Original ${KIND[work.kind]}: “${work.title}” by ${at(work.creator)}`,
    ...work.sources.map((s) => `Made from “${s.title}” by ${at(s.creator)}`),
    `${BRAND} Content ID: ${work.hcid}`,
    `Source: ${url}`,
  ].join(" | ");
  const terms = work.licence.effective;
  const stricter = (Object.keys(terms) as (keyof Terms)[]).some((key) => terms[key] !== work.licence.own[key]);
  return (
    <>
      <PageHead title="Content passport" hint="A lasting record of the source and terms." />
      <div className="cols">
        <section className="card stack">
          {isNew && work.is_mine && <Note tone="good"><strong>Your work is registered.</strong> Copy the credit below and paste it wherever you share this.</Note>}
          {work.hidden && <Note tone="bad">This work is hidden after a review. The record stays so the history is clear.</Note>}
          {work.withdrawn && <Note tone="warn">The creator withdrew this work. It can no longer be reused. The record stays for works already made from it.</Note>}
          {work.media ? <MediaView media={work.media} title={work.title} by={at(work.creator)} eyebrow="Registered sound" />
            : !work.hidden && !work.withdrawn && <Note>The creator shares this file with followers only.</Note>}
          <div className="stack tight">
            <div><StatusTag status={work.claim_status} /></div>
            <h2 style={{ fontSize: 24 }}>{work.title}</h2>
            <div className="between"><span className="code">{work.hcid}</span><CopyButton className="link" text={work.hcid} label="Copy ID" /></div>
            <p className="small muted">{STATUS[work.claim_status].meaning}</p>
          </div>
          <dl className="facts">
            <div><dt>{work.corrected ? "Creator, after review" : "Claimed by"}</dt><dd><PersonLink person={work.creator} /></dd></div>
            {work.corrected && <div><dt>First registered by</dt><dd><PersonLink person={work.registered_by} /></dd></div>}
            <div><dt>First registered on {BRAND}<span>Not proof of when it was made</span></dt><dd>{day(work.registered_at)}</dd></div>
            {(work.earlier_url || work.earlier_date) && (
              <div><dt>Posted earlier elsewhere<span>Stated by the creator, not checked</span></dt>
                <dd>{work.earlier_date && day(work.earlier_date)} {work.earlier_url && <a href={work.earlier_url} rel="nofollow ugc noopener noreferrer" target="_blank">Open link</a>}</dd></div>
            )}
            {work.others_work_note && <div><dt>Includes other people’s work<span>{work.others_work_note}</span></dt></div>}
            <div><dt>Reuses on {BRAND}</dt><dd><Link href={`/c/${work.hcid}/lineage`}>{plural(work.reuses, "reuse")}</Link></dd></div>
          </dl>
          {work.sources.length > 0 && (
            <div className="stack tight">
              <h3>Made from</h3>
              {work.sources.map((source) => <WorkItem key={source.hcid} work={source} showStatus />)}
              {work.source_disputed && <Note tone="warn">The credit for a source changed after a review. The creators are agreeing terms.</Note>}
            </div>
          )}
          <div className="stack tight" id="terms">
            <h3>What you may do with it</h3>
            <ul className="stack tight">
              {TERM_QUESTIONS.map(({ key }) => <li key={key} className="row" style={{ flexWrap: "nowrap" }}><Icon name="shield" /> {termSentence(key, terms[key])}</li>)}
              <li className="row" style={{ flexWrap: "nowrap" }}><Icon name="link" /> Credit is always required.</li>
            </ul>
            {stricter && <p className="small muted">These are the strictest terms of every work in the chain.</p>}
            <p className="small muted">Version {work.licence.number}, since {day(work.licence.since)}. Copyright exceptions in the law still apply.</p>
          </div>
          <CopyButton className="btn primary wide" text={credit} label="Copy credit" />
          {!work.withdrawn && !work.hidden && !work.is_mine && terms.remix !== "no" && <Link className="btn wide" href={`/reuse/${work.hcid}`}>Reuse this</Link>}
          {work.is_mine && <Link className="btn wide" href={`/c/${work.hcid}/licence`}>Change the terms</Link>}
        </section>
        <aside className="stack">
          <section className="card stack">
            <h2>Creator</h2>
            <div className="row"><Avatar person={work.creator} /><div><strong>{work.creator.name}</strong><div className="small"><PersonLink person={work.creator} /></div></div></div>
          </section>
          <section className="card stack tight">
            <h2>About this record</h2>
            <p>This passport shows what people have stated and what reviewers have checked. It is not a legal ruling on ownership.</p>
            <details><summary className="link">File fingerprint</summary><p className="code">{work.sha256}</p></details>
          </section>
          <section className="stack tight">
            <h2>More</h2>
            <Link className="item" href={`/c/${work.hcid}/lineage`}><Icon name="link" /><span><strong>View lineage</strong><br /><span className="muted">What it came from and what came from it</span></span></Link>
            {work.post && <Link className="item" href={`/p/${work.post}`}><Icon name="comment" /><span><strong>View the post</strong><br /><span className="muted">Likes and comments</span></span></Link>}
            {!work.is_mine && <Link className="item" href={`/dispute?work=${work.hcid}`}><Icon name="flag" /><span><strong>Something is wrong</strong><br /><span className="muted">Dispute the credit or send a legal notice</span></span></Link>}
          </section>
        </aside>
      </div>
    </>
  );
}
