import { Legal } from "@/components/legal";

export default function Privacy() {
  return (
    <Legal title="Privacy notice">
      <h2>What we keep</h2>
      <ul>
        <li><strong>Account:</strong> name, username, email, date of birth and a scrambled password. We ask for the date of birth only to check that you are an adult.</li>
        <li><strong>Google, if you sign in with it:</strong> Google gives us your name, email and an account number. We cannot see your Google password, contacts or files. Google knows that you signed in here.</li>
        <li><strong>Content:</strong> posts, files, comments, passports and terms.</li>
        <li><strong>Disputes:</strong> statements and evidence.</li>
      </ul>
      <h2>Who can see it</h2>
      <ul>
        <li>Passports are public. So are posts you share with everyone.</li>
        <li>Email and date of birth are never shown to other people.</li>
        <li>Only you and the reviewers can open your evidence. We log each time a reviewer does.</li>
        <li>We remove location and device details from the copy of a file that others see.</li>
      </ul>
      <h2>Cookies</h2><p>We use two, to keep you signed in and to protect forms. There are no advertising or tracking cookies.</p>
      <h2>Deleting your data</h2><p>You can delete your account in Settings. We remove your details, posts and files. Passports that others built on stay without your name. We keep dispute records only as long as the law requires.</p>
    </Legal>
  );
}
