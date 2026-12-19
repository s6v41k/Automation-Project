<script setup>
import { RouterLink } from "vue-router";
import LegalPage from "../../components/LegalPage.vue";
import CompanyDetails from "../../components/CompanyDetails.vue";
import { COMPANY } from "../../config/company";
</script>

<template>
  <LegalPage title="Privacy Policy">
    <p>
      This explains what personal data LoopCasts collects, why, who sees it, how long we keep it, and
      what you can do about it. We've tried to keep it short and specific to what this site actually does.
    </p>

    <h2>1. Who is responsible</h2>
    <p>We are the controller of the data described here.</p>
    <CompanyDetails contact="privacyEmail" />

    <h2>2. What we collect, and why</h2>
    <table>
      <thead>
        <tr>
          <th>Data</th>
          <th>Why</th>
          <th>Legal basis</th>
          <th>How long</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td>
            <strong>Account:</strong> email address, password (stored only as a bcrypt hash — never in
            readable form), your plan and its start/end dates, whether access is active, whether your
            email is verified, your email preferences (renewal reminders, course reminders, new-course emails), your personal invite code
          </td>
          <td>To create and run your account and give you access to what you bought</td>
          <td>Contract</td>
          <td>Until you delete your account</td>
        </tr>
        <tr>
          <td>
            <strong>Consent records:</strong> when you accepted the Terms and Privacy Policy (and which
            version), and when you accepted them again at checkout
          </td>
          <td>To be able to show what you agreed to</td>
          <td>Legitimate interest (proof of consent)</td>
          <td>With your account (and with the order, see below)</td>
        </tr>
        <tr>
          <td>
            <strong>Learning progress:</strong> which lessons you have completed and where you stopped in
            each video
          </td>
          <td>To resume where you left off and show your progress</td>
          <td>Contract</td>
          <td>Until you delete your account</td>
        </tr>
        <tr>
          <td>
            <strong>Certificates:</strong> the name you type when you claim a certificate, the course and
            the date. Anyone you give the certificate's code or link to can see exactly this, and nothing
            else about you
          </td>
          <td>To issue and verify your certificate</td>
          <td>Contract</td>
          <td>Until you delete your account (the certificate then stops verifying)</td>
        </tr>
        <tr>
          <td>
            <strong>Support messages:</strong> your email address, subject and message when you use the
            contact form or ask the help assistant to pass a question to our team
          </td>
          <td>To answer you</td>
          <td>Legitimate interest (answering your request)</td>
          <td>12 months, then deleted automatically (or with your account)</td>
        </tr>
        <tr>
          <td>
            <strong>Help assistant chats:</strong> the questions you type into the assistant. They are not
            linked to your account
          </td>
          <td>To answer your question</td>
          <td>Legitimate interest (helping visitors)</td>
          <td>We don't store chats; the automation tool that runs the assistant keeps its run log for about 14 days</td>
        </tr>
        <tr>
          <td>
            <strong>Security codes:</strong> one-time login codes and email-verification / password-reset
            links
          </td>
          <td>To keep your account secure</td>
          <td>Contract; legitimate interest (security)</td>
          <td>Valid for minutes to 24 hours; expired ones are purged automatically</td>
        </tr>
        <tr>
          <td>
            <strong>Orders and invoices:</strong> date, plan, price, invoice number, amounts, VAT, payment
            status. For business customers also name, company, VAT number and country
          </td>
          <td>To bill you and to keep the accounts the law requires</td>
          <td>Contract; legal obligation (accounting and tax)</td>
          <td>As long as Belgian accounting and tax law requires — <strong>even if you delete your account</strong></td>
        </tr>
        <tr>
          <td>
            <strong>Bank payments we receive:</strong> date, amount, payer name, payment reference
          </td>
          <td>To match payments to invoices and activate your plan</td>
          <td>Contract; legal obligation</td>
          <td>As long as accounting and tax law requires</td>
        </tr>
        <tr>
          <td>
            <strong>Team licences:</strong> if you buy one and invite colleagues, the email address you
            enter for each of them, and which account they joined
          </td>
          <td>To send the invitation and give the colleague access under your plan</td>
          <td>Contract (with the buyer), legitimate interest (the colleague)</td>
          <td>An invitation is deleted once accepted, cancelled or after 14 days. The link to the team ends when anyone leaves or the buyer deletes their account</td>
        </tr>
        <tr>
          <td>
            <strong>Saved courses:</strong> the courses you tapped the heart on
          </td>
          <td>To show them back to you in the catalogue</td>
          <td>Contract</td>
          <td>Until you remove them or delete your account</td>
        </tr>
        <tr>
          <td>
            <strong>Course page views:</strong> only a number per course per day. No IP address, cookie or account
            is attached to it
          </td>
          <td>To show how many people looked at a course and which courses are popular</td>
          <td>Legitimate interest (it is not personal data once counted)</td>
          <td>Kept as long as the course exists</td>
        </tr>
        <tr>
          <td>
            <strong>Course reviews:</strong> the rating and text you write, and the name you choose to show
            next to it (never your email address)
          </td>
          <td>To show other visitors what customers think of a course</td>
          <td>Consent (you choose to write one)</td>
          <td>Until you remove the review or delete your account. Reviews are public while they exist. If you report someone else's review, we keep your report (not shown to them) until staff have handled it or you delete your account</td>
        </tr>
        <tr>
          <td>
            <strong>Server logs:</strong> IP address, time, the page or API address requested
          </td>
          <td>Security, abuse prevention, fixing faults</td>
          <td>Legitimate interest</td>
          <td>Up to 30 days</td>
        </tr>
      </tbody>
    </table>
    <p>
      We only ask for what's needed to run an account: to sign up we need an email address and a
      password. We don't ask for your name, phone number or address.
    </p>

    <h2>3. What we don't do</h2>
    <ul>
      <li>No analytics, advertising or tracking cookies, and no social-media pixels.</li>
      <li>No third-party scripts, fonts or embeds are loaded on this site.</li>
      <li>We don't sell personal data, and we don't use it for anything other than what's listed above.</li>
    </ul>

    <h2>4. Who else sees your data</h2>
    <p>
      Companies that process data for us (our "subprocessors") are listed on the
      <RouterLink to="/subprocessors">Subprocessors</RouterLink> page. Today that includes <strong>Google</strong>, whose
      Gemini API we use (a) to suggest which invoice an incoming bank payment belongs to (see section 7) and (b)
      to power the help assistant. For (a) the data sent is the payment (date, amount, payer name, payment
      reference) and the open invoices it might match. For (b) it is the text you type into the assistant and
      the earlier messages of that chat. Your account is never attached, and the assistant can't see it. Don't
      type personal details into the assistant: if you need help with your own account or order, use the contact
      form. We never send passwords, login data or what you watch.
    </p>
    <p>
      If you choose to pay by card, <strong>Stripe</strong> processes the payment on its own page. Stripe
      receives your email address, the amount and the invoice number, plus the card details you enter there. We
      never see your card number; we only learn whether the payment succeeded. Paying by bank transfer involves
      no one but your bank and ours.
    </p>
    <p>
      We may also share data with professional advisers such as accountants or lawyers where needed, under
      a duty of confidentiality, and with authorities where the law requires it.
    </p>

    <h2>5. Transfers outside the EEA</h2>
    <p>
      Google may process data in countries outside the European Economic Area. Such transfers rely on
      safeguards recognised by EU law, such as the European Commission's Standard Contractual Clauses or an
      adequacy decision.
    </p>

    <h2>6. Your rights</h2>
    <p>
      You can ask to see your data, correct it, delete it, restrict or object to how we use it, receive it
      in a portable format, and withdraw any consent you gave. Most of this you can do yourself:
    </p>
    <ul>
      <li>
        <strong>Download everything we hold about you</strong> — "Your data" section of your account page
        (a JSON file).
      </li>
      <li>
        <strong>Delete your account</strong> — same section. Your account, sign-in data and preferences are
        erased. <em>Invoices and the orders behind them are kept</em>, detached from your account, because
        accounting and tax law oblige us to; that is a lawful reason to keep them despite an erasure
        request.
      </li>
      <li>
        <strong>Stop reminder, course-reminder or new-course emails</strong> (plan renewal, "carry on with your course", new releases) — the switches on your account
        page, or the unsubscribe link in the email itself. Course-reminder and new-course emails are off until you switch them on.
      </li>
    </ul>
    <p>
      For anything else, write to <a :href="`mailto:${COMPANY.privacyEmail}`">{{ COMPANY.privacyEmail }}</a>. We'll answer within one month. If you're not happy with the outcome you can complain to the Belgian
      Data Protection Authority (Gegevensbeschermingsautoriteit / Autorité de protection des données) or the
      authority in your own country.
    </p>

    <h2>7. Automated matching of payments</h2>
    <p>
      Each day an automated process looks at bank payments we've received that aren't yet linked to an
      invoice and uses an AI model to suggest the best-matching invoice. When the model is very confident,
      the match is recorded automatically and the plan activates; anything less certain is checked by a
      person first. This decides whether and when <em>your payment is recorded</em>, nothing else. If you
      think a payment was matched wrongly, contact us and we'll review it.
    </p>

    <h2>8. Security</h2>
    <p>
      Passwords are hashed with bcrypt. Every login needs a one-time code sent to your email as well as your
      password. Failed logins are rate-limited, changing or resetting your password signs out every other
      session, and access to our systems is restricted to what's needed. We do <strong>not</strong> hold
      SOC 2, ISO 27001 or similar certification, and we don't claim to.
    </p>
    <p>
      We keep automatic database backups for <strong>14 days</strong>, so we can recover
      from a failure. A copy is kept at a storage provider, encrypted on our side before it is uploaded, so the
      provider cannot read it, and it follows the same 14 days. When you delete your account, your data is gone from the live system straight away and
      disappears from the backups as they expire, at most 14 days later; if we ever have to restore a backup
      we erase accounts that were already deleted again.
    </p>

    <h2>9. Children</h2>
    <p>This site is not meant for anyone under 16, and we don't knowingly collect their data.</p>

    <h2>10. Changes</h2>
    <p>
      If we change this policy in a way that matters, we'll tell you by email or when you next log in. The
      date at the top always shows the current version.
    </p>
  </LegalPage>
</template>
