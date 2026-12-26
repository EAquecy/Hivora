"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Feed } from "@/components/post";
import { PageHead, useMe } from "@/components/shell";
import { useLoad } from "@/components/ui";
import { WorkItem } from "@/components/works";
import { BRAND } from "@/lib/brand";
import type { Work } from "@/lib/types";

export default function Home() {
  const { me } = useMe();
  const [tab, setTab] = useState<"latest" | "following">("latest");
  const { data } = useLoad<{ works: Work[] }>("discover");
  return (
    <>
      <PageHead title={BRAND} hint="Original content and the people behind it." />
      <div className="cols">
        <div className="stack">
          {me && (
            <div className="chips" role="group" aria-label="Feed">
              <button className="chip" aria-pressed={tab === "latest"} onClick={() => setTab("latest")}>Latest</button>
              <button className="chip" aria-pressed={tab === "following"} onClick={() => setTab("following")}>Following</button>
            </div>
          )}
          <Feed
            key={tab}
            query={tab === "following" ? "following=1" : ""}
            empty={tab === "following"
              ? <><p>Posts from people you follow show up here.</p><Link className="btn" href="/discover">Find creators</Link></>
              : <><p>Nothing here yet. Be the first to share something.</p><Link className="btn primary" href="/create">Create a post</Link></>}
          />
        </div>
        <aside className="stack">
          {Boolean(data?.works.length) && (
            <section className="stack tight">
              <div className="between"><h2>Most reused originals</h2><Link className="link" href="/discover">See all</Link></div>
              {data!.works.slice(0, 4).map((work) => <WorkItem key={work.hcid} work={work} />)}
            </section>
          )}
          <FindSource />
        </aside>
      </div>
    </>
  );
}

function FindSource() {
  const router = useRouter();
  return (
    <form
      className="note stack tight"
      onSubmit={(event) => {
        event.preventDefault();
        const id = String(new FormData(event.currentTarget).get("id")).trim().toUpperCase();
        if (id) router.push(`/c/${encodeURIComponent(id)}`);
      }}
    >
      <label htmlFor="find-id"><strong>Find a content source</strong><br />Paste a Content ID to see its creator, credits and terms.</label>
      <div className="field"><input id="find-id" name="id" placeholder="HCID-AUD-…" autoComplete="off" /></div>
      <button className="btn">Find source</button>
    </form>
  );
}
