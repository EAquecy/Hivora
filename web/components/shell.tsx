"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, post } from "@/lib/api";
import type { Me } from "@/lib/types";
import { BRAND } from "@/lib/brand";
import { Icon, type IconName } from "./icons";
import { Avatar, Loading, Logo, Note, useAction, useTitle } from "./ui";

type Session = { me: Me | null | undefined; refresh: () => Promise<void>; setMe: (me: Me | null) => void };
const SessionContext = createContext<Session>({ me: undefined, refresh: async () => {}, setMe: () => {} });
export const useMe = () => useContext(SessionContext);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>();
  const pathname = usePathname();
  const refresh = useCallback(() => api<Me | null>("me").then(setMe, () => setMe((old) => old ?? null)), []);
  // Moving between pages also refreshes the count of unread alerts.
  useEffect(() => {
    void refresh();
  }, [refresh, pathname]);
  return <SessionContext value={{ me, refresh, setMe }}>{children}</SessionContext>;
}

export function Shell({ children }: { children: ReactNode }) {
  const { me } = useMe();
  const pathname = usePathname();
  const profile = me ? `/u/${me.handle}` : "/login";
  const items: { href: string; label: string; icon: IconName; mobile?: boolean }[] = [
    { href: "/", label: "Home", icon: "home", mobile: true },
    { href: "/discover", label: "Discover", icon: "search", mobile: true },
    { href: "/create", label: "Create", icon: "plus", mobile: true },
    { href: "/rights", label: "Rights", icon: "shield", mobile: true },
    { href: profile, label: me ? "Profile" : "Sign in", icon: "user", mobile: true },
    ...(me ? [{ href: "/settings", label: "Settings", icon: "settings" as const }] : []),
    ...(me?.is_reviewer ? [{ href: "/staff", label: "Review area", icon: "flag" as const }] : []),
  ];
  const current = (href: string) => {
    const section = pathname.startsWith("/c/") || pathname.startsWith("/claims") ? "/rights" : pathname;
    return href === section || (href !== "/" && section.startsWith(`${href}/`)) ? ("page" as const) : undefined;
  };
  const bell = me && (
    <Link href="/notifications" className="bell" aria-label={`Notifications, ${me.unread} unread`}>
      <Icon name="bell" />
      {me.unread > 0 && <b aria-hidden="true">{me.unread > 99 ? "99+" : me.unread}</b>}
    </Link>
  );
  return (
    <div className="shell">
      <a className="skip" href="#content">Skip to content</a>
      <aside className="sidebar">
        <Logo light />
        {me && (
          <Link href={profile} className="whoami">
            <Avatar person={me} />
            <span><strong>{me.name}</strong><br /><span className="muted">@{me.handle}</span></span>
          </Link>
        )}
        <nav className="nav" aria-label="Main">
          {items.map((item) => (
            <Link key={item.label} href={item.href} aria-current={current(item.href)}>
              <Icon name={item.icon} /> {item.label}
            </Link>
          ))}
        </nav>
        <div>
          <div className="motto"><strong>Create together.</strong><span>Get credited together.</span></div>
          <p className="small" style={{ marginTop: 12 }}><Link href="/terms">Terms</Link> · <Link href="/privacy">Privacy</Link> · <Link href="/takedown">Legal notices</Link></p>
        </div>
      </aside>
      <header className="topbar">
        <Logo light />
        <div className="row">
          {bell}
          {me ? <Link href="/settings" className="bell" aria-label="Settings"><Icon name="settings" /></Link> : <Link href="/login">Sign in</Link>}
        </div>
      </header>
      <main className="main" id="content">
        {me && !me.email_verified && <ConfirmEmail email={me.email} />}
        {children}
      </main>
      <nav className="tabbar" aria-label="Main, phone">
        {items.filter((i) => i.mobile).map((item) => (
          <Link key={item.label} href={item.href} aria-current={current(item.href)}>
            <span><Icon name={item.icon} /></span> {item.label}
          </Link>
        ))}
      </nav>
    </div>
  );
}

function ConfirmEmail({ email }: { email: string }) {
  const { run, busy, error } = useAction();
  const [sent, setSent] = useState(false);
  return (
    <div style={{ marginBottom: 20 }}>
      <Note tone="warn">
        <strong>Confirm your email to start posting.</strong> We sent a link to {email}.{" "}
        {sent ? "Sent again." : (
          <button className="link" disabled={busy} onClick={() => run(async () => { await post("auth/resend"); setSent(true); })}>
            Send it again
          </button>
        )}
        {error && <div role="alert">{error.message}</div>}
      </Note>
    </div>
  );
}

export function PageHead({ title, hint, children }: { title: string; hint?: ReactNode; children?: ReactNode }) {
  const { me } = useMe();
  useTitle(title);
  return (
    <div className="pagehead">
      <div>
        <h1>{title}</h1>
        {hint && <p>{hint}</p>}
        {children}
      </div>
      <div className="actions">
        {me ? (
          <>
            <Link href="/notifications" className="bell" aria-label={`Notifications, ${me.unread} unread`}>
              <Icon name="bell" />
              {me.unread > 0 && <b aria-hidden="true">{me.unread > 99 ? "99+" : me.unread}</b>}
            </Link>
            <Link href={`/u/${me.handle}`} aria-label="Your profile"><Avatar person={me} /></Link>
          </>
        ) : me === null && (
          <>
            <Link className="btn" href="/login">Sign in</Link>
            <Link className="btn primary" href="/signup">Join {BRAND}</Link>
          </>
        )}
      </div>
    </div>
  );
}

/** Pages that need an account. Sends people to sign in and back again. */
export function SignedIn({ children }: { children: (me: Me) => ReactNode }) {
  const { me } = useMe();
  const router = useRouter();
  useEffect(() => {
    if (me === null) router.replace(`/login?next=${encodeURIComponent(location.pathname + location.search)}`);
  }, [me, router]);
  return me ? <>{children(me)}</> : <Loading />;
}
