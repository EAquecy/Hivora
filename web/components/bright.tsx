"use client";

import Image from "next/image";
import Link from "next/link";
import type { ReactNode } from "react";
import { BRAND } from "@/lib/brand";
import { Icon, type IconName } from "./icons";
import { useTitle } from "./ui";

const TILES: { href: string; icon: IconName; label: string; hint: string; tone: string }[] = [
  { href: "/create?kind=image", icon: "image", label: "Photo", hint: "Or a meme", tone: "image" },
  { href: "/create?kind=audio", icon: "audio", label: "Sound", hint: "Music, voice, a joke", tone: "audio" },
  { href: "/create?kind=video", icon: "video", label: "Video", hint: "Up to 3 minutes", tone: "video" },
  { href: "/create?register=1", icon: "shield", label: "Register", hint: "Get a passport", tone: "register" },
];

export function MakeTiles({ name }: { name: string }) {
  return (
    <section className="make" aria-labelledby="make-title">
      <h2 id="make-title">What are you sharing, {name.trim().split(/\s+/)[0]}?</h2>
      <div className="tiles">
        {TILES.map((tile) => (
          <Link key={tile.label} href={tile.href} className={`tile ${tile.tone}`}>
            <Icon name={tile.icon} /><strong>{tile.label}</strong><span>{tile.hint}</span>
          </Link>
        ))}
      </div>
    </section>
  );
}

export function Welcome() {
  useTitle("Welcome");
  return (
    <section className="hero">
      <div className="stack">
        <h1>Content may travel. <span>Credit should follow.</span></h1>
        <p>Post your sounds, photos and videos. When someone reuses them on {BRAND}, your name stays attached.</p>
        <div className="row"><Link className="btn honey" href="/signup">Join {BRAND}</Link><Link className="btn clear" href="/discover">Look around</Link></div>
      </div>
      <Image src="/welcome.jpg" width={1284} height={722} alt="Three creators laughing around a microphone" priority sizes="(max-width: 1080px) 100vw, 560px" />
    </section>
  );
}

const STEPS: { icon: IconName; tone: string; title: string; text: string }[] = [
  { icon: "plus", tone: "image", title: "Post it", text: "Share a photo, a sound, a video or a few words." },
  { icon: "shield", tone: "register", title: "Register it", text: "Your work gets a public passport with your name, the date and your terms." },
  { icon: "share", tone: "video", title: "Get credited", text: "When people reuse it here, the credit links back to you." },
];

export function HowItWorks() {
  return (
    <section className="stack tight">
      <h2>How it works</h2>
      <ol className="steps">
        {STEPS.map((step) => (
          <li key={step.title}>
            <span className={`badge ${step.tone}`}><Icon name={step.icon} /></span>
            <span><strong>{step.title}</strong><br /><span className="muted">{step.text}</span></span>
          </li>
        ))}
      </ol>
    </section>
  );
}

/** An empty list that says what will appear there. */
export function Empty({ icon, tone = "register", title, children }: { icon: IconName; tone?: string; title: string; children?: ReactNode }) {
  return (
    <div className="card empty">
      <span className={`badge big ${tone}`}><Icon name={icon} /></span>
      <h2>{title}</h2>
      {children}
    </div>
  );
}
