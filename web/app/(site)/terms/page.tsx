import Link from "next/link";
import { Legal } from "@/components/legal";
import { BRAND } from "@/lib/brand";

export default function Terms() {
  return (
    <Legal title="Terms of use">
      <h2>Who can join</h2><p>You must be 18 or older.</p>
      <h2>Your work stays yours</h2><p>Posting does not transfer ownership to {BRAND}. You let us store your work, make copies in other formats and show it to the people you chose.</p>
      <h2>Registering a work</h2>
      <ul>
        <li>Register only what you made, or have permission for.</li>
        <li>A passport records your claim. It is not a legal certificate, and the date shows when it was first registered here.</li>
        <li>A claim covers this recording, photo or video. It does not cover a phrase, an idea, a template or traditional material.</li>
        <li>Get a parent or guardian’s agreement before you post a child.</li>
      </ul>
      <h2>Reusing a work</h2>
      <ul>
        <li>Always credit the source. Follow the terms on its passport.</li>
        <li>If a work was built on other works, you need a yes from each creator.</li>
        <li>You can only license what you added yourself.</li>
        <li>One approval covers one published work.</li>
        <li>If a review changes who gets the credit, you have 30 days to agree terms with the right creator.</li>
      </ul>
      <h2>Disputes</h2><p>A reviewer hears both sides and explains the decision. You can appeal once, within 14 days, to a different reviewer. People who make false reports in bad faith lose the right to open disputes. See also <Link href="/takedown">legal notices</Link>.</p>
      <h2>What is not allowed</h2><p>Harassment, threats, sexual content involving children, scams, and pretending to be someone else. We hide content that breaks these rules.</p>
    </Legal>
  );
}
