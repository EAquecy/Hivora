"use client";

import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { Composer } from "@/components/composer";
import { PageHead, SignedIn } from "@/components/shell";
import { Loading } from "@/components/ui";

export default function Create() {
  return <Suspense fallback={<Loading />}><Page /></Suspense>;
}

function Page() {
  const search = useSearchParams();
  const register = search.get("register") === "1";
  const kind = (["image", "audio", "video"] as const).find((k) => k === search.get("kind"));
  return (
    <SignedIn>
      {() => (
        <>
          <PageHead title={register ? "Register original" : "Create post"} hint={register ? "Give your work a public passport." : "Share text, photos, audio or video."} />
          <div className="cols">
            <Composer startRegistered={register} startKind={kind} />
            <aside className="stack">
              <section className="card stack tight">
                <h2>What registering does</h2>
                <p>It creates a public passport with your name, the date and your terms. When others reuse your work here, the credit stays attached.</p>
                <p>It records your claim. It does not prove legal ownership.</p>
              </section>
              <section className="card stack tight">
                <h2>What is stored</h2>
                <p><strong>Public:</strong> title, your name, date, terms and a fingerprint of the file.</p>
                <p><strong>Private:</strong> your original file. We remove location and device details from the copy other people see.</p>
              </section>
              <div className="note"><strong>Using someone else’s work?</strong><br />Open its passport and choose “Reuse this” so the credit is added for you.</div>
            </aside>
          </div>
        </>
      )}
    </SignedIn>
  );
}
