"use client";

import Link from "next/link";
import { useState } from "react";
import { Empty } from "@/components/bright";
import { PageHead, SignedIn, useMe } from "@/components/shell";
import { Avatar, Loading, useAction, useLoad } from "@/components/ui";
import { BRAND } from "@/lib/brand";
import { post } from "@/lib/api";
import type { Notice } from "@/lib/types";
import { ago } from "@/lib/words";

export default function NotificationsPage() {
  return <SignedIn>{() => <Page />}</SignedIn>;
}

function Page() {
  const { refresh } = useMe();
  const { data, error, reload } = useLoad<Notice[]>("notifications");
  const [kind, setKind] = useState<"" | "rights" | "social">("");
  const action = useAction();
  if (!data) return <Loading error={error} />;
  const shown = data.filter((n) => !kind || n.kind === kind);
  return (
    <>
      <PageHead title="Notifications" hint="Activity on your posts, works and disputes." />
      <section className="stack" style={{ maxWidth: 760 }}>
        <div className="between">
          <div className="chips" role="group" aria-label="Show">
            {([["", "All"], ["rights", "Rights"], ["social", "Social"]] as const).map(([value, label]) => <button key={value} className="chip" aria-pressed={kind === value} onClick={() => setKind(value)}>{label}</button>)}
          </div>
          {data.some((n) => !n.read) && <button className="link" disabled={action.busy} onClick={() => action.run(async () => { await post("notifications"); reload(); await refresh(); })}>Mark all as read</button>}
        </div>
        <div className="stack tight">
          {shown.map((n) => (
            <Link key={n.id} href={n.link} className={`item${n.read ? "" : " new"}`}>
              <Avatar person={n.actor ?? { handle: null, name: BRAND }} />
              <span className="grow"><strong>{n.text}</strong><br /><span className="muted">{ago(n.created_at)}{!n.read && " · New"}</span></span>
            </Link>
          ))}
          {!shown.length && <Empty icon="bell" tone="audio" title="Nothing new yet"><p>Likes, comments, credits and requests show up here.</p></Empty>}
        </div>
      </section>
    </>
  );
}
