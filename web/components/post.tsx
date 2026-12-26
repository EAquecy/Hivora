"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, post as send } from "@/lib/api";
import type { Post } from "@/lib/types";
import { ago, at } from "@/lib/words";
import { Icon } from "./icons";
import { MediaView } from "./media";
import { useMe } from "./shell";
import { Avatar, CopyButton, Field, Note, PersonLink, useAction, useLoad } from "./ui";

export function PostCard({ post, onGone }: { post: Post; onGone: () => void }) {
  const { me } = useMe();
  const router = useRouter();
  const [like, setLike] = useState({ liked: post.liked, likes: post.likes });
  const [reporting, setReporting] = useState(false);
  const { run, busy, error } = useAction();
  const work = post.credit?.passport;
  const url = typeof location === "undefined" ? "" : `${location.origin}/p/${post.id}`;

  const needAccount = () => router.push(`/login?next=/p/${post.id}`);
  return (
    <article className="card post" aria-label={`Post by ${post.author.name}`}>
      <div className="between">
        <div className="row" style={{ flexWrap: "nowrap" }}>
          <Avatar person={post.author} />
          <div>
            <strong>{post.author.name}</strong>
            <div className="small muted">
              <PersonLink person={post.author} /> · <Link href={`/p/${post.id}`}><time dateTime={post.created_at}>{ago(post.created_at)}</time></Link>
              {post.visibility === "followers" && " · Followers only"}
            </div>
          </div>
        </div>
        {me && (
          <details className="menu">
            <summary aria-label="More actions">···</summary>
            <div>
              {post.is_mine ? (
                <button
                  disabled={busy}
                  onClick={() => {
                    const warning = work ? "Delete this post? The passport stays, marked as withdrawn, and new reuses stop." : "Delete this post?";
                    if (confirm(warning)) run(async () => { await api(`posts/${post.id}`, { method: "DELETE" }); onGone(); });
                  }}
                >
                  Delete post
                </button>
              ) : (
                <>
                  <Link href={`/dispute?post=${post.id}`}>Report a credit problem</Link>
                  <button onClick={() => setReporting(true)}>Report for safety</button>
                </>
              )}
            </div>
          </details>
        )}
      </div>
      {post.text && <p className="pre">{post.text}</p>}
      {post.media && <MediaView media={post.media} title={work?.title ?? (post.text.slice(0, 80) || `Post by ${post.author.name}`)} by={at(post.author)} eyebrow={work ? "Registered sound" : "Sound"} />}
      <div className="postbar">
        <button
          aria-pressed={like.liked}
          aria-label={`Like, ${like.likes}`}
          disabled={busy}
          onClick={() => me ? run(async () => setLike(await api(`posts/${post.id}/like`, { method: like.liked ? "DELETE" : "POST" }))) : needAccount()}
        >
          <Icon name="heart" /> {like.likes}
        </button>
        <Link href={`/p/${post.id}`} aria-label={`Comments, ${post.comments}`}><Icon name="comment" /> {post.comments}</Link>
        <CopyButton text={url} label="Copy link" className="" />
        {work?.available && !post.is_mine && <Link href={`/reuse/${work.hcid}`}><Icon name="share" /> Reuse</Link>}
      </div>
      {post.credit && (
        <div className="credit">
          {post.credit.sources.map((source) => (
            <Link key={source.hcid} href={`/c/${source.hcid}`}><Icon name="link" /> Made from “{source.title}” by {at(source.creator)}</Link>
          ))}
          {work && <Link href={`/c/${work.hcid}`}><Icon name="shield" /> {post.credit.sources.length ? "View passport" : `Registered by ${at(work.creator)} · View passport`}</Link>}
        </div>
      )}
      {reporting && <ReportForm id={post.id} close={() => setReporting(false)} />}
      {error && <Note tone="bad" alert>{error.message}</Note>}
    </article>
  );
}

function ReportForm({ id, close }: { id: string; close: () => void }) {
  const { run, busy, error } = useAction();
  const [done, setDone] = useState(false);
  if (done) return <Note tone="good">Thank you. A reviewer will look at this post.</Note>;
  return (
    <form
      className="stack tight"
      onSubmit={(event) => {
        event.preventDefault();
        const data = Object.fromEntries(new FormData(event.currentTarget));
        void run(async () => { await send(`posts/${id}/report`, data); setDone(true); });
      }}
    >
      <Field label="What is wrong?">
        {(p) => (
          <select {...p} name="reason" required defaultValue="">
            <option value="" disabled>Choose one</option>
            <option value="abuse">Harassment or hate</option>
            <option value="child_safety">A child may be at risk</option>
            <option value="sexual">Sexual content</option>
            <option value="violence">Violence or threats</option>
            <option value="spam">Spam or scam</option>
            <option value="other">Something else</option>
          </select>
        )}
      </Field>
      <Field label="Anything to add? (optional)">{(p) => <input {...p} name="note" maxLength={500} />}</Field>
      {error && <Note tone="bad" alert>{error.message}</Note>}
      <div className="row"><button className="btn primary slim" disabled={busy}>Send report</button><button type="button" className="btn slim" onClick={close}>Cancel</button></div>
    </form>
  );
}

type Page = { posts: Post[]; next: string | null };

export function Feed({ query, empty }: { query: string; empty: React.ReactNode }) {
  const { data, error, setData } = useLoad<Page>(`posts?${query}`);
  const more = useAction();
  if (!data) return error ? <Note tone="bad" alert>{error.message}</Note> : <p className="empty" role="status">Loading…</p>;
  if (!data.posts.length) return <div className="card empty">{empty}</div>;
  return (
    <div className="stack">
      {data.posts.map((item) => (
        <PostCard key={item.id} post={item} onGone={() => setData({ ...data, posts: data.posts.filter((p) => p.id !== item.id) })} />
      ))}
      {more.error && <Note tone="bad" alert>{more.error.message}</Note>}
      {data.next && (
        <button
          className="btn"
          disabled={more.busy}
          onClick={() => more.run(async () => {
            const page = await api<Page>(`posts?${data.next}`);
            setData({ posts: [...data.posts, ...page.posts], next: page.next });
          })}
        >
          Show more
        </button>
      )}
    </div>
  );
}
