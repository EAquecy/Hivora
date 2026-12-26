import Link from "next/link";

export default function NotFound() {
  return (
    <main className="empty" style={{ minHeight: "100vh", placeContent: "center" }}>
      <h1>We could not find that page</h1>
      <p>It may have been removed, or the link may be wrong.</p>
      <Link className="btn primary" href="/">Go home</Link>
    </main>
  );
}
