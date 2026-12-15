<script setup>
import { RouterLink } from "vue-router";
import LegalPage from "../../components/LegalPage.vue";
import { COMPANY } from "../../config/company";
</script>

<template>
  <LegalPage title="Data Processing Agreement">
    <p>
      This agreement applies to <strong>team licences</strong> (and any other business customer whose staff or
      members have accounts with us). It meets the requirements of Article 28 of the GDPR. It is part of the
      <RouterLink to="/terms">Terms of Service</RouterLink>, so it applies as soon as you order a team licence
      and accept them — no separate signature is needed. If you need a signed copy, write to
      <a :href="`mailto:${COMPANY.privacyEmail}`">{{ COMPANY.privacyEmail }}</a>.
    </p>

    <h2>1. Roles</h2>
    <p>
      For the personal data of your members that we handle in order to give them access, you are the
      <strong>controller</strong> and LoopCasts is your <strong>processor</strong>. This agreement does not
      cover data for which we are the controller — your own billing details and our server logs, for example.
      Those are described in the <RouterLink to="/privacy">Privacy Policy</RouterLink>.
    </p>

    <h2>2. What the processing is</h2>
    <ul>
      <li><strong>Subject matter and purpose:</strong> providing your members with accounts and access to the courses.</li>
      <li><strong>Duration:</strong> the life of the licence, then deletion as set out in section 8.</li>
      <li><strong>Data subjects:</strong> your employees or other members you give access to.</li>
      <li>
        <strong>Data:</strong> email address, plan and dates, whether access is active, account-security data,
        and a record of the terms accepted. No special categories of personal data.
      </li>
      <li><strong>Nature:</strong> storing the data, showing it to the member, and sending service emails (login codes, reminders).</li>
    </ul>

    <h2>3. Our obligations</h2>
    <ul>
      <li>
        We process the data only on your documented instructions — the Terms and your use of the service are
        those instructions — unless the law requires otherwise, in which case we tell you first where we may.
      </li>
      <li>Everyone who can access the data is bound by confidentiality.</li>
      <li>We apply the security measures in section 5.</li>
      <li>
        We help you answer requests from your members about their data. Members can also download or delete their
        own data from their account page.
      </li>
      <li>We help you meet your obligations on security, breach notification and impact assessments, as far as they relate to this processing.</li>
      <li>
        We tell you of a personal-data breach affecting your data without undue delay and, where feasible, within
        48 hours of becoming aware of it, with the information we have.
      </li>
      <li>We give you the information needed to show we comply with this agreement, and allow reasonable audits on advance notice, at your cost.</li>
    </ul>

    <h2>4. Subprocessors</h2>
    <p>
      You authorise us to use the subprocessors on the <RouterLink to="/subprocessors">Subprocessors</RouterLink>
      page. We bind each to data-protection terms no less protective than these. We'll tell you at least 30 days
      before adding or replacing one; if you object on reasonable data-protection grounds and we can't resolve it,
      you may end the licence and receive a proportional refund for the unused period.
    </p>

    <h2>5. Security measures</h2>
    <ul>
      <li>Passwords are stored only as bcrypt hashes.</li>
      <li>Every login needs a one-time code sent to the member's verified email address.</li>
      <li>Login attempts are rate-limited, and changing or resetting a password ends all other sessions.</li>
      <li>Encrypted connections (HTTPS) on every production endpoint.</li>
      <li>Access to production systems and data is limited to authorised staff and protected by credentials.</li>
      <li>Internal automation reaches the data only through an authenticated internal interface.</li>
    </ul>

    <h2>6. International transfers</h2>
    <p>
      We transfer personal data outside the European Economic Area only with safeguards recognised by EU law,
      such as Standard Contractual Clauses.
    </p>

    <h2>7. Your obligations</h2>
    <p>
      You confirm you have a lawful basis for giving us your members' data, that you've told them as the law
      requires, and that your instructions comply with data-protection law.
    </p>

    <h2>8. Deletion and return</h2>
    <p>
      Within 30 days after the licence ends, or earlier on request, we delete your members' accounts or return
      the data, unless the law requires us to keep some of it (invoices and the records behind them, for
      example). Members can also export their data at any time.
    </p>

    <h2>9. Liability and law</h2>
    <p>
      Liability under this agreement is subject to the limits in the Terms of Service. Belgian law applies, and
      the courts of Ghent have jurisdiction.
    </p>
  </LegalPage>
</template>
