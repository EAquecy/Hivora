"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { use, useState } from "react";
import { PostCard } from "@/components/post";
import { PageHead, useMe } from "@/components/shell";
import { Avatar, Loading, Note, PersonLink, useAction, useLoad } from "@/components/ui";
import { WorkItem } from "@/components/works";
import { api, post as send } from "@/lib/api";
import type { Comment, Post } from "@/lib/types";
import { ago } from "@/lib/words";

export default function PostPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const router = useRouter();
  const { data, error } = useLoad<Post>(`posts/${id}`);
  if (!data) return <Loading error={error} />;
  const works = [...(data.credit?.sources ?? []), ...(data.credit?.passport ? [data.credit.passport] : [])];
  return (
    <>
      <PageHead title="Post" hint="Join the conversation and trace the source." />
      <div className="cols">
        <div className="stack">
          <PostCard post={data} onGone={() => router.push("/")} />
          <Comments id={id} />
        </div>
        <aside className="stack">
          <section className="card stack tight">
            <h2>Source and credit</h2>
            {works.map((work) => <WorkItem key={work.hcid} work={work} showStatus />)}
            {!works.length && <p>No source was recorded for this post.</p>}
          </section>
        </aside>
      </div>
    </>
  );
}

function Comments({ id }: { id: string }) {
  const { me } = useMe();
  const { data, error, setData } = useLoad<Comment[]>(`posts/${id}/comments`);
  const [text, setText] = useState("");
  const action = useAction();
  return (
    <section className="card stack">
      <h2>Comments</h2>
      {!data ? <Loading error={error} /> : data.map((comment) => (
        <div key={comment.id} className="row" style={{ alignItems: "flex-start", flexWrap: "nowrap" }}>
          <Avatar person={comment.author} />
          <div className="grow">
            <strong>{comment.author.name}</strong> <span className="small muted"><PersonLink person={comment.author} /> · {ago(comment.created_at)}</span>
            <p className="pre">{comment.text}</p>
          </div>
          {comment.can_delete && (
            <button className="link danger" disabled={action.busy} onClick={() => action.run(async () => {
              await api(`comments/${comment.id}`, { method: "DELETE" });
              setData(data.filter((c) => c.id !== comment.id));
            })}>Delete</button>
          )}
        </div>
      ))}
      {data && !data.length && <p className="muted">No comments yet.</p>}
      {me ? (
        <form className="row" style={{ flexWrap: "nowrap" }} onSubmit={(e) => {
          e.preventDefault();
          void action.run(async () => {
            const made = await send<Comment>(`posts/${id}/comments`, { text });
            setData([...(data ?? []), made]);
            setText("");
          });
        }}>
          <div className="field grow"><input aria-label="Write a comment" placeholder="Write a comment…" value={text} onChange={(e) => setText(e.target.value)} maxLength={500} required /></div>
          <button className="btn primary" disabled={action.busy}>Send</button>
        </form>
      ) : me === null && <Link href={`/login?next=/p/${id}`}>Sign in to comment</Link>}
      {action.error && <Note tone="bad" alert>{action.error.message}</Note>}
    </section>
  );
}
