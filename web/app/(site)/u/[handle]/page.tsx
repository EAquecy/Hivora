"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { use, useState } from "react";
import { Empty } from "@/components/bright";
import { Feed } from "@/components/post";
import { PageHead, useMe } from "@/components/shell";
import { Avatar, colourOf, Loading, Note, useAction, useLoad } from "@/components/ui";
import { WorkItem } from "@/components/works";
import { api } from "@/lib/api";
import type { Profile, Work } from "@/lib/types";
import { day } from "@/lib/words";

export default function ProfilePage({ params }: { params: Promise<{ handle: string }> }) {
  const { handle } = use(params);
  const { me } = useMe();
  const router = useRouter();
  const { data, error, reload } = useLoad<Profile>(`people/${handle}`);
  const originals = useLoad<{ works: Work[] }>(`discover?by=${handle}`);
  const [tab, setTab] = useState<"posts" | "originals">("posts");
  const action = useAction();
  if (!data) return <Loading error={error} />;
  const toggle = (what: "follow" | "block", on: boolean) => {
    if (!me) return router.push(`/login?next=/u/${handle}`);
    if (what === "block" && on && !confirm(`Block @${handle}? You will not see each other’s posts or comments.`)) return;
    void action.run(async () => { await api(`people/${handle}/${what}`, { method: on ? "POST" : "DELETE" }); reload(); });
  };
  return (
    <>
      <PageHead title="Creator profile" />
      <div className="banner" style={{ background: colourOf(data) }}>CONTENT MAY TRAVEL.<span>Credit should follow.</span></div>
      <div className="profile">
        <Avatar person={data} big />
        <div className="grow" style={{ minWidth: 200 }}><h2>{data.name}</h2><p className="muted">@{data.handle}</p></div>
        <div className="row">
          {data.is_me ? <Link className="btn" href="/settings">Edit profile</Link> : (
            <>
              {!data.blocked && <button className={`btn${data.following ? "" : " primary"}`} disabled={action.busy} onClick={() => toggle("follow", !data.following)}>{data.following ? "Following" : "Follow"}</button>}
              <button className="btn danger" disabled={action.busy} onClick={() => toggle("block", !data.blocked)}>{data.blocked ? "Unblock" : "Block"}</button>
            </>
          )}
        </div>
      </div>
      {data.bio && <p style={{ margin: "16px 0 0" }}>{data.bio}</p>}
      {action.error && <Note tone="bad" alert>{action.error.message}</Note>}
      <div className="cols" style={{ marginTop: 24 }}>
        <div className="stack">
          <div className="chips" role="group" aria-label="Show">
            <button className="chip" aria-pressed={tab === "posts"} onClick={() => setTab("posts")}>Posts</button>
            <button className="chip" aria-pressed={tab === "originals"} onClick={() => setTab("originals")}>Registered works</button>
          </div>
          {data.blocked ? <div className="card empty">You blocked this person.</div>
            : tab === "posts" ? <Feed query={`author=${handle}`} empty={<Empty icon="image" tone="image" title="No posts yet">{data.is_me && <Link className="btn primary" href="/create">Create your first post</Link>}</Empty>} />
            : <div className="stack tight">
                {originals.data?.works.map((work) => <WorkItem key={work.hcid} work={work} showStatus />)}
                {originals.data?.works.length === 0 && <Empty icon="shield" title="Nothing registered yet">{data.is_me && <Link className="btn primary" href="/create?register=1">Register an original</Link>}</Empty>}
              </div>}
        </div>
        <aside className="card">
          <h2 style={{ marginBottom: 12 }}>About</h2>
          <dl className="facts">
            <div><dt>Followers</dt><dd>{data.followers.toLocaleString("en-GB")}</dd></div>
            <div><dt>Registered works</dt><dd>{data.originals.toLocaleString("en-GB")}</dd></div>
            <div><dt>Joined</dt><dd>{day(data.joined)}</dd></div>
          </dl>
        </aside>
      </div>
    </>
  );
}
