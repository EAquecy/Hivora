import { Legal } from "@/components/legal";
import { NOTICE_EMAIL } from "@/lib/brand";

export default function Takedown() {
  return (
    <Legal title="Legal notices">
      <h2>If something here breaks the law or your rights</h2>
      <p>Open the post or passport, choose “Something is wrong” or “Report a credit problem”, then “Legal notice”. These go to the front of the queue. A reviewer can hide the content while the case is heard, and the person who posted it can reply.</p>
      <h2>Without an account</h2>
      <p>{NOTICE_EMAIL ? <>Write to <a href={`mailto:${NOTICE_EMAIL}`}>{NOTICE_EMAIL}</a>.</> : "The address for notices will be published here before launch."}</p>
      <p>Include the link, what is wrong, why you have the right to complain, and how we can reach you.</p>
      <h2>Credit disputes are different</h2>
      <p>If you only want credit, open a dispute. The work stays up with a label while it is reviewed.</p>
    </Legal>
  );
}
