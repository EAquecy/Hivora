"use client";

import { post } from "@/lib/api";
import { PageHead } from "./shell";
import { Field, Note, useAction } from "./ui";

export function StaffGate({ onOpen }: { onOpen: () => void }) {
  const { run, busy, error } = useAction();
  return (
    <>
      <PageHead title="Review area" hint="Confirm it is you before you open private cases." />
      <form className="card stack" style={{ maxWidth: 460 }} onSubmit={(e) => {
        e.preventDefault();
        const password = new FormData(e.currentTarget).get("password");
        void run(async () => { await post("staff/unlock", { password }); onOpen(); });
      }}>
        <Field label="Your password" hint="The review area stays open for 30 minutes." error={error?.fields.password}>
          {(p) => <input {...p} name="password" type="password" autoComplete="current-password" required />}
        </Field>
        {error && !error.fields.password && <Note tone="bad" alert>{error.message}</Note>}
        <button className="btn primary" disabled={busy}>Open review area</button>
      </form>
    </>
  );
}
