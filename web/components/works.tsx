import Link from "next/link";
import type { ClaimStatus, Work } from "@/lib/types";
import { at, KIND, plural, STATUS } from "@/lib/words";
import { Icon } from "./icons";
import { Tag } from "./ui";

export const StatusTag = ({ status }: { status: ClaimStatus }) => <Tag tone={STATUS[status].tone}>{STATUS[status].label}</Tag>;

export function WorkItem({ work, showStatus = false }: { work: Work; showStatus?: boolean }) {
  return (
    <Link className="item" href={`/c/${work.hcid}`}>
      <span style={{ color: "var(--primary)", display: "flex" }}><Icon name={work.kind} /></span>
      <span className="grow">
        <strong>{work.title}</strong>
        <br />
        <span className="muted">
          {at(work.creator)} · {work.reuses === undefined ? KIND[work.kind] : plural(work.reuses, "reuse")}
        </span>
      </span>
      {showStatus ? <StatusTag status={work.claim_status} /> : <Icon name="arrow" />}
    </Link>
  );
}
