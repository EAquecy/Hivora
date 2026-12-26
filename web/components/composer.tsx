"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type DragEvent } from "react";
import { ApiError, post as send } from "@/lib/api";
import { BRAND } from "@/lib/brand";
import type { Kind, Post, Purpose, Terms, Work } from "@/lib/types";
import { upload, type Uploaded } from "@/lib/upload";
import { at, KIND } from "@/lib/words";
import { Icon } from "./icons";
import { MediaView } from "./media";
import { Field, Note, TermsPicker, useAction } from "./ui";
import { useMe } from "./shell";

const FORMATS: Record<Kind, { accept: string; hint: string }> = {
  image: { accept: "image/jpeg,image/png,image/webp,image/gif", hint: "JPEG, PNG, WebP or GIF, up to 10 MB" },
  audio: { accept: "audio/*,.m4a", hint: "MP3, M4A, WAV, OGG or WebM, up to 25 MB and 10 minutes" },
  video: { accept: "video/mp4,video/quicktime,video/webm", hint: "MP4, MOV or WebM, up to 45 MB and 3 minutes" },
};
const TABS: { kind: Kind | null; label: string }[] = [
  { kind: "video", label: "Video" }, { kind: "image", label: "Photo" }, { kind: "audio", label: "Audio" }, { kind: null, label: "Text" },
];

export function Composer({ reuse, startRegistered = false, startKind = "image" }: {
  reuse?: { source: Work; purpose: Purpose; limits: Terms };
  startRegistered?: boolean;
  startKind?: Kind;
}) {
  const { me } = useMe();
  const router = useRouter();
  const [kind, setKind] = useState<Kind | null>(reuse ? reuse.source.kind : startKind);
  const [file, setFile] = useState<Uploaded | null>(null);
  const [sending, setSending] = useState(false);
  const [text, setText] = useState("");
  const [visibility, setVisibility] = useState("public");
  const [register, setRegister] = useState(Boolean(reuse) || startRegistered);
  const [title, setTitle] = useState("");
  const [others, setOthers] = useState<boolean | null>(null);
  const [othersNote, setOthersNote] = useState("");
  const [earlierUrl, setEarlierUrl] = useState("");
  const [earlierDate, setEarlierDate] = useState("");
  const [declared, setDeclared] = useState(false);
  const [terms, setTerms] = useState<Terms>(reuse?.limits ?? { remix: "yes", commercial: "ask", adverts: "ask" });
  const { run, busy, error, clear } = useAction();
  const registering = register && kind !== null;
  const field = error?.fields ?? {};
  const nested = field.registration;

  const publish = () => run(async () => {
    if (kind && !file) throw new ApiError(`Add a ${KIND[kind]} first, or choose Text.`, 0);
    if (registering && others === null) throw new ApiError("Say whether this includes someone else’s work.", 0);
    const made = await send<Post>("posts", {
      text, visibility, media: kind ? file!.id : null,
      source: reuse?.source.hcid ?? null, purpose: reuse?.purpose ?? "personal",
      registration: registering ? {
        title, includes_others_work: others, others_work_note: othersNote, declaration: declared,
        earlier_url: earlierUrl, earlier_date: earlierDate || null, terms,
      } : null,
    });
    router.push(made.credit?.passport ? `/c/${made.credit.passport.hcid}?new=1` : `/p/${made.id}`);
  });

  return (
    <form className="card stack" onSubmit={(event) => { event.preventDefault(); void publish(); }}>
      <div>
        <h2>{reuse ? "Your version" : "New post"}</h2>
        <p className="muted small">{reuse ? "Upload what you made. The credit is added for you." : "Choose what you are sharing."}</p>
      </div>
      <div className="chips" role="group" aria-label="Type of post">
        {TABS.filter((tab) => !reuse || tab.kind).map((tab) => (
          <button
            key={tab.label} type="button" className={`chip ${tab.kind ?? ""}`} aria-pressed={kind === tab.kind} disabled={sending}
            onClick={() => { setKind(tab.kind); setFile(null); clear(); }}
          >
            {tab.label}
          </button>
        ))}
      </div>
      {kind && <FilePicker key={kind} kind={kind} file={file} onFile={setFile} onSending={setSending} title={title || "Your upload"} by={me ? `@${me.handle}` : ""} />}
      {file?.existing && (
        <Note tone="warn">
          <strong>This exact file is already registered</strong> as <Link href={`/c/${file.existing.hcid}`}>“{file.existing.title}”</Link> by {at(file.existing.creator)}.{" "}
          You can <Link href={`/reuse/${file.existing.hcid}`}>reuse it with credit</Link>, or{" "}
          <Link href={`/dispute?work=${file.existing.hcid}&kind=ownership`}>tell us if you made it</Link>.
        </Note>
      )}
      <Field label="Caption" error={field.text}>
        {(p) => <textarea {...p} value={text} onChange={(e) => setText(e.target.value)} maxLength={2000} placeholder={kind ? "Say something about it" : "What is on your mind?"} />}
      </Field>
      <Field label="Who can see this post?" hint={registering && visibility === "followers" ? "The passport itself is always public, but only your followers can play or view the file." : undefined}>
        {(p) => (
          <select {...p} value={visibility} onChange={(e) => setVisibility(e.target.value)}>
            <option value="public">Everyone</option>
            <option value="followers">My followers</option>
          </select>
        )}
      </Field>
      {kind && !reuse && (
        <label className="switch">
          <span><strong>Register this as my original</strong><span>Creates a public passport with your credit and your terms</span></span>
          <input type="checkbox" role="switch" checked={register} onChange={(e) => setRegister(e.target.checked)} />
        </label>
      )}
      {registering && (
        <>
          <Field label="Title" error={nested && !title ? "Give it a title." : undefined}>
            {(p) => <input {...p} value={title} onChange={(e) => setTitle(e.target.value)} maxLength={120} required />}
          </Field>
          <fieldset className="stack tight">
            <legend>{reuse ? "Besides the source above, does it include anyone else’s work?" : "Does it include anyone else’s work?"}</legend>
            <p className="small muted">For example music, footage, a photo, traditional material, or something made with AI.</p>
            <label className="option"><input type="radio" name="others" checked={others === false} onChange={() => setOthers(false)} /><span>No, {reuse ? "the rest is mine" : "it is all mine"}</span></label>
            <label className="option"><input type="radio" name="others" checked={others === true} onChange={() => setOthers(true)} /><span>Yes, and I have permission for it</span></label>
          </fieldset>
          {others && (
            <Field label="Whose work is it, and where is it from?" hint="This is shown on the passport.">
              {(p) => <textarea {...p} value={othersNote} onChange={(e) => setOthersNote(e.target.value)} maxLength={500} required />}
            </Field>
          )}
          <h3>What may others do with it?</h3>
          {reuse && <p className="small muted">Your terms cannot be looser than those of “{reuse.source.title}”.</p>}
          <TermsPicker value={terms} onChange={setTerms} limits={reuse?.limits} />
          <details>
            <summary className="link">Already posted it somewhere else?</summary>
            <div className="stack" style={{ marginTop: 12 }}>
              <Field label="Earliest link (optional)" hint={`Helps if someone else says they made it. The passport only proves when you registered on ${BRAND}.`}>
                {(p) => <input {...p} type="url" value={earlierUrl} onChange={(e) => setEarlierUrl(e.target.value)} placeholder="https://" />}
              </Field>
              <Field label="Date you first posted it (optional)">
                {(p) => <input {...p} type="date" value={earlierDate} max={new Date().toISOString().slice(0, 10)} onChange={(e) => setEarlierDate(e.target.value)} />}
              </Field>
            </div>
          </details>
          <label className="check">
            <input type="checkbox" checked={declared} onChange={(e) => setDeclared(e.target.checked)} />
            <span>I made this, or have permission for everything in it. If a child appears in it, their parent or guardian has agreed.</span>
          </label>
        </>
      )}
      {error && <Note tone="bad" alert>{error.message}</Note>}
      <button className="btn primary wide" disabled={busy || sending || (registering && !declared)}>
        {busy ? "Publishing…" : sending ? "Waiting for the upload…" : registering ? "Register and publish" : "Publish"}
      </button>
    </form>
  );
}

function FilePicker({ kind, file, onFile, onSending, title, by }: {
  kind: Kind; file: Uploaded | null; onFile: (file: Uploaded | null) => void; onSending: (busy: boolean) => void; title: string; by: string;
}) {
  const [progress, setProgress] = useState<{ share: number; waiting: boolean } | null>(null);
  const [problem, setProblem] = useState("");
  const [over, setOver] = useState(false);
  const control = useRef<AbortController>(null);
  useEffect(() => () => control.current?.abort(), []);

  const start = async (chosen?: File) => {
    if (!chosen) return;
    const abort = (control.current = new AbortController());
    setProblem("");
    setProgress({ share: 0, waiting: false });
    onSending(true);
    try {
      onFile(await upload(chosen, kind, (share, waiting) => !abort.signal.aborted && setProgress({ share, waiting }), abort.signal));
    } catch (error) {
      if (!abort.signal.aborted) setProblem(error instanceof ApiError ? error.message : "That upload did not finish. Try again.");
    } finally {
      setProgress(null);
      onSending(false);
    }
  };
  const drop = (event: DragEvent) => {
    event.preventDefault();
    setOver(false);
    void start(event.dataTransfer.files[0]);
  };

  if (file) {
    return (
      <div className="stack tight">
        <MediaView media={file} title={title} by={by} />
        <button type="button" className="link" style={{ justifySelf: "start" }} onClick={() => onFile(null)}>Choose a different file</button>
      </div>
    );
  }
  if (progress) {
    const percent = Math.round(progress.share * 100);
    return (
      <div className="drop" style={{ cursor: "default" }}>
        <strong role="status">{progress.waiting ? "Connection lost. Trying again…" : percent === 100 ? "Checking the file…" : `Uploading ${percent}%`}</strong>
        <progress max={1} value={progress.share} aria-label="Upload progress" />
        <button type="button" className="link danger" onClick={() => control.current?.abort()}>Cancel</button>
      </div>
    );
  }
  return (
    <div className="stack tight">
      <label className={`drop ${kind}${over ? " over" : ""}`} onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={drop}>
        <span className={`badge big ${kind}`}><Icon name={kind} /></span>
        <strong>Choose a {KIND[kind]}</strong>
        <span className="small">{FORMATS[kind].hint}</span>
        <input className="sr" type="file" accept={FORMATS[kind].accept} onChange={(e) => { void start(e.target.files?.[0]); e.target.value = ""; }} />
      </label>
      {problem && <Note tone="bad" alert>{problem}</Note>}
    </div>
  );
}
