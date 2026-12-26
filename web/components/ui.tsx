"use client";

import Link from "next/link";
import { useCallback, useEffect, useId, useState, type ReactNode } from "react";
import { api, ApiError } from "@/lib/api";
import { BRAND } from "@/lib/brand";
import type { Person, Terms } from "@/lib/types";
import { TERM_QUESTIONS, ANSWER } from "@/lib/words";
import type { Answer } from "@/lib/types";

export function Logo({ light = false, href = "/" }: { light?: boolean; href?: string }) {
  const hexagon = (x: number, y: number) =>
    [[9.45, 0], [4.73, 8.18], [-4.73, 8.18], [-9.45, 0], [-4.73, -8.18], [4.73, -8.18]].map(([a, b]) => `${a + x},${b + y}`).join(" ");
  return (
    <Link href={href} className={`logo${light ? " light" : ""}`}>
      <svg viewBox="0 0 38 40" fill="none" stroke="currentColor" strokeWidth="2.7" strokeLinejoin="round" aria-hidden="true">
        <polygon points={hexagon(11, 20)} />
        <polygon points={hexagon(26, 10.5)} />
        <polygon points={hexagon(26, 29.5)} />
      </svg>
      {BRAND}
    </Link>
  );
}

const COLOURS = ["#7037d8", "#0b7a55", "#d12f62", "#2463d6", "#b0308f", "#b84a00"];

/** Each person keeps one colour everywhere. */
export function colourOf(person: Person) {
  const key = person.handle ?? "";
  return key ? COLOURS[[...key].reduce((sum, c) => sum + c.charCodeAt(0), 0) % COLOURS.length] : "#6b6279";
}

export function Avatar({ person, big = false }: { person: Person; big?: boolean }) {
  const words = person.name.trim().split(/\s+/);
  const initials = (words.length > 1 ? [...words[0]][0] + [...words[words.length - 1]][0] : [...words[0]].slice(0, 2).join("")).toUpperCase();
  return (
    <span className={`avatar${big ? " big" : ""}`} style={{ background: colourOf(person) }} aria-hidden="true">
      {initials}
    </span>
  );
}

export function PersonLink({ person }: { person: Person }) {
  return person.handle ? <Link href={`/u/${person.handle}`}>@{person.handle}</Link> : <span>{person.name}</span>;
}

export const Tag = ({ tone = "neutral", children }: { tone?: string; children: ReactNode }) => (
  <span className={`tag ${tone}`}>{children}</span>
);

export const Note = ({ tone = "", children, alert = false }: { tone?: string; children: ReactNode; alert?: boolean }) => (
  <div className={`note ${tone}`} role={alert ? "alert" : undefined}>{children}</div>
);

export function useTitle(title: string) {
  useEffect(() => {
    document.title = `${title} · ${BRAND}`;
  }, [title]);
}

/** Load something from the API and keep it. */
export function useLoad<T>(path: string | null) {
  const [state, setState] = useState<{ path: string | null; data?: T; error?: ApiError }>({ path });
  const [round, setRound] = useState(0);
  useEffect(() => {
    if (path === null) return;
    let live = true;
    api<T>(path).then(
      (data) => live && setState({ path, data }),
      (error: ApiError) => live && setState({ path, error }),
    );
    return () => {
      live = false;
    };
  }, [path, round]);
  const fresh = state.path === path;
  return {
    data: fresh ? state.data : undefined,
    error: fresh ? state.error : undefined,
    reload: useCallback(() => setRound((n) => n + 1), []),
    setData: useCallback((data: T) => setState({ path, data }), [path]),
  };
}

/** Run something once at a time and remember what went wrong. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const run = async (work: () => Promise<unknown>) => {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      await work();
    } catch (problem) {
      setError(problem instanceof ApiError ? problem : new ApiError("Something went wrong. Try again.", 0));
    } finally {
      setBusy(false);
    }
  };
  return { run, busy, error, clear: () => setError(null) };
}

export function Loading({ error }: { error?: ApiError }) {
  if (!error) return <p className="empty" role="status">Loading…</p>;
  return (
    <div className="card empty" role="alert">
      <h2>{error.status === 404 ? "We could not find that" : "That did not load"}</h2>
      <p>{error.status === 404 ? "It may have been removed, or you may not have access to it." : error.message}</p>
      <Link className="btn" href="/">Go home</Link>
    </div>
  );
}

export function Field({ label, hint, error, children }: {
  label: string;
  hint?: ReactNode;
  error?: string;
  children: (props: { id: string; "aria-describedby"?: string; "aria-invalid"?: boolean }) => ReactNode;
}) {
  const id = useId();
  const about = hint || error ? `${id}-about` : undefined;
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children({ id, "aria-describedby": about, "aria-invalid": error ? true : undefined })}
      {about && (
        <div id={about}>
          {hint && <div className="hint">{hint}</div>}
          {error && <div className="error">{error}</div>}
        </div>
      )}
    </div>
  );
}

const ORDER: Answer[] = ["yes", "ask", "no"];

/** The three licence questions. `limits` greys out answers looser than the source allows. */
export function TermsPicker({ value, onChange, limits }: { value: Terms; onChange: (terms: Terms) => void; limits?: Terms }) {
  const name = useId();
  const allowed = (key: keyof Terms, answer: Answer) => {
    const rank = ORDER.indexOf(answer);
    if (limits && rank < ORDER.indexOf(limits[key])) return false;
    if (key !== "remix" && value.remix === "no") return answer === "no";
    return !(key === "adverts" && rank < ORDER.indexOf(value.commercial));
  };
  const set = (key: keyof Terms, answer: Answer) => {
    const next = { ...value, [key]: answer };
    if (next.remix === "no") next.commercial = next.adverts = "no";
    if (ORDER.indexOf(next.adverts) < ORDER.indexOf(next.commercial)) next.adverts = next.commercial;
    onChange(next);
  };
  return (
    <div className="stack">
      {TERM_QUESTIONS.map(({ key, question }) => (
        <fieldset key={key} className="field">
          <legend>{question}</legend>
          <div className="segment" style={{ marginTop: 6 }}>
            {ORDER.map((answer) => (
              <label key={answer}>
                <input
                  type="radio"
                  name={`${name}-${key}`}
                  checked={value[key] === answer}
                  disabled={!allowed(key, answer)}
                  onChange={() => set(key, answer)}
                />
                {ANSWER[answer]}
              </label>
            ))}
          </div>
        </fieldset>
      ))}
      <p className="small muted">Credit is always required, whatever you choose.</p>
    </div>
  );
}

export function CopyButton({ text, label, className = "btn" }: { text: string; label: string; className?: string }) {
  const [state, setState] = useState<"" | "copied" | "failed">("");
  return (
    <button
      type="button"
      className={className}
      onClick={() =>
        navigator.clipboard.writeText(text).then(
          () => {
            setState("copied");
            setTimeout(() => setState(""), 2500);
          },
          () => setState("failed"),
        )
      }
    >
      <span aria-live="polite">{state === "copied" ? "Copied" : state === "failed" ? "Could not copy" : label}</span>
    </button>
  );
}
