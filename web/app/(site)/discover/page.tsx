"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Empty } from "@/components/bright";
import { Icon } from "@/components/icons";
import { PageHead } from "@/components/shell";
import { Avatar, Loading, useLoad } from "@/components/ui";
import { WorkItem } from "@/components/works";
import type { Person, Work } from "@/lib/types";

const KINDS = [["", "All"], ["audio", "Sounds"], ["image", "Photos and memes"], ["video", "Videos"]];

export default function Discover() {
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState("");
  useEffect(() => {
    const timer = setTimeout(() => setQuery(text.trim()), 300);
    return () => clearTimeout(timer);
  }, [text]);
  const { data, error } = useLoad<{ works: Work[]; people: Person[] }>(`discover?${new URLSearchParams({ q: query, kind })}`);
  return (
    <>
      <PageHead title="Discover" hint="Find original sounds, photos, videos and the people who made them." />
      <div className="stack">
        <div className="search" role="search">
          <Icon name="search" />
          <input type="search" value={text} onChange={(e) => setText(e.target.value)} aria-label="Search" placeholder="Search creators, titles or a Content ID" />
        </div>
        <div className="chips" role="group" aria-label="Type">
          {KINDS.map(([value, label]) => <button key={value} className={`chip ${value}`} aria-pressed={kind === value} onClick={() => setKind(value)}>{label}</button>)}
        </div>
        {!data ? <Loading error={error} /> : (
          <div className="cols">
            <section className="stack tight" aria-live="polite">
              <h2>{query ? "Registered works" : "Most reused originals"}</h2>
              {data.works.map((work) => <WorkItem key={work.hcid} work={work} />)}
              {!data.works.length && (query
                ? <Empty icon="search" tone="video" title={`Nothing matches “${query}”`}><p>Try a shorter word, a username or a Content ID.</p></Empty>
                : <Empty icon="shield" title="No registered works yet"><p>Register a photo, sound or video and it will be listed here.</p><Link className="btn primary" href="/create?register=1">Register an original</Link></Empty>)}
            </section>
            <aside className="stack">
              {data.people.length > 0 && (
                <section className="stack tight">
                  <h2>People</h2>
                  {data.people.map((person) => (
                    <Link key={person.handle} className="item" href={`/u/${person.handle}`}>
                      <Avatar person={person} /><span><strong>{person.name}</strong><br /><span className="muted">@{person.handle}</span></span>
                    </Link>
                  ))}
                </section>
              )}
              <div className="note"><strong>Credit matters</strong><br />Open a work to see how you may use it. Being listed here does not prove legal ownership.</div>
            </aside>
          </div>
        )}
      </div>
    </>
  );
}
