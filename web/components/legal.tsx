import type { ReactNode } from "react";
import { PageHead } from "./shell";
import { Note } from "./ui";

export function Legal({ title, children }: { title: string; children: ReactNode }) {
  return (
    <>
      <PageHead title={title} />
      <div className="prose">
        <Note tone="warn"><strong>Draft.</strong> This describes how the site works today. A lawyer must review it before anyone outside the team joins.</Note>
        {children}
      </div>
    </>
  );
}
