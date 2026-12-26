"use client";

import Image from "next/image";
import type { ReactNode } from "react";
import { Logo, useTitle } from "./ui";

export function AuthPage({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  useTitle(title);
  return (
    <div className="auth">
      <div className="pitch">
        <Logo light />
        <Image src="/welcome.jpg" width={1284} height={722} alt="Three creators laughing around a microphone" priority sizes="50vw" />
        <div className="big">Content may travel.<span>Credit should follow.</span></div>
        <p>Share what you make, and give your work a source people can check.</p>
      </div>
      <main className="panel"><div className="stack"><div><h1>{title}</h1>{hint && <p className="muted">{hint}</p>}</div>{children}</div></main>
    </div>
  );
}

/** Only follow links back into this site. */
export function safeNext(value: string | null) {
  return value && /^\/(?![/\\])/.test(value) ? value : "/";
}

export function linkToken() {
  const hash = new URLSearchParams(location.hash.slice(1));
  return { uid: hash.get("uid") ?? "", token: hash.get("token") ?? "" };
}
