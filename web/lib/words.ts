import { BRAND } from "./brand";
import type { Answer, ClaimBrief, ClaimKind, ClaimStatus, Kind, Person, Purpose, Terms } from "./types";

export const day = (iso: string) =>
  new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

export function ago(iso: string) {
  const minutes = Math.floor((Date.now() - new Date(iso).getTime()) / 60000);
  if (minutes < 1) return "now";
  if (minutes < 60) return `${minutes}m`;
  if (minutes < 60 * 24) return `${Math.floor(minutes / 60)}h`;
  if (minutes < 60 * 24 * 7) return `${Math.floor(minutes / (60 * 24))}d`;
  return day(iso);
}

export const length = (seconds: number | null) =>
  seconds === null ? "" : `${Math.floor(seconds / 60)}:${String(Math.round(seconds) % 60).padStart(2, "0")}`;

export const at = (person: Person) => (person.handle ? `@${person.handle}` : person.name);
export const plural = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString("en-GB")} ${n === 1 ? one : many}`;

export const KIND: Record<Kind, string> = { image: "photo", audio: "sound", video: "video" };

export const STATUS: Record<ClaimStatus, { label: string; tone: string; meaning: string }> = {
  unverified: {
    label: "Unverified claim",
    tone: "neutral",
    meaning: `This person says they made it. Nobody has checked. The date shows when it was first registered on ${BRAND}, not when it was made.`,
  },
  reviewed: { label: "Evidence reviewed", tone: "good", meaning: "A reviewer looked at the creator’s evidence and accepted it. This is not a legal ruling." },
  disputed: { label: "Disputed", tone: "bad", meaning: "Someone else says they made this. A reviewer is looking at both sides." },
  corrected: { label: "Credit corrected", tone: "warn", meaning: "A review found that someone other than the person who registered this made it." },
};

export const PURPOSE: Record<Purpose, { label: string; hint: string }> = {
  personal: { label: "Personal or creative", hint: "Remixes, reactions and memes that nobody pays you for" },
  commercial: { label: "Commercial", hint: "Something you sell or are paid to make" },
  advert: { label: "Advert", hint: "Promoting a brand, product or service" },
};

export const TERM_QUESTIONS: { key: keyof Terms; question: string }[] = [
  { key: "remix", question: "May others reuse or remix it?" },
  { key: "commercial", question: "May they make money from it?" },
  { key: "adverts", question: "May they use it in adverts?" },
];

export const ANSWER: Record<Answer, string> = { yes: "Yes", ask: "Ask me first", no: "No" };

export function termSentence(key: keyof Terms, answer: Answer) {
  const what = { remix: "Reusing or remixing this", commercial: "Commercial use", adverts: "Use in adverts" }[key];
  return { yes: `${what} is allowed, with credit.`, ask: `${what} needs permission first.`, no: `${what} is not allowed.` }[answer];
}

export const CLAIM_KIND: Record<ClaimKind, { label: string; hint: string }> = {
  ownership: { label: "I made this", hint: "Someone registered my work as theirs" },
  missing_credit: { label: "My work is in this, without credit", hint: "Ask for a source link to your original" },
  wrong_link: { label: "The source link is wrong", hint: "These two works are not connected" },
  legal_notice: { label: "Legal notice", hint: "This breaks the law or my rights and should come down" },
};

export function claimState(claim: ClaimBrief): { label: string; tone: string } {
  if (claim.state === "withdrawn") return { label: "Withdrawn", tone: "neutral" };
  if (claim.state === "appealed") return { label: "Under appeal", tone: "warn" };
  if (claim.state === "open")
    return claim.waiting_reply ? { label: "Waiting for a reply", tone: "warn" } : { label: "In review", tone: "warn" };
  return claim.outcome === "upheld" ? { label: "Upheld", tone: "good" } : { label: "Not upheld", tone: "neutral" };
}

export const HISTORY: Record<string, string> = {
  "claim.filed": "opened the dispute",
  "claim.answered": "replied",
  "claim.withdrawn": "withdrew the dispute",
  "claim.decided": "made a decision",
  "claim.appealed": "appealed",
  "claim.appeal_decided": "decided the appeal",
  "content.hidden": "hid the content during review",
  "evidence.added": "added evidence",
  "evidence.opened": "opened private evidence",
};
