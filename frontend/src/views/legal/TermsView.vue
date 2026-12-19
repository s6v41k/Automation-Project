<script setup>
import { RouterLink } from "vue-router";
import LegalPage from "../../components/LegalPage.vue";
import CompanyDetails from "../../components/CompanyDetails.vue";
import { GRACE_PERIOD_DAYS, WITHDRAWAL_DAYS } from "../../config/company";
</script>

<template>
  <LegalPage title="Terms of Service">
    <p>
      These terms are the agreement between you and LoopCasts for using this website and the courses on it.
      By ticking the box when you sign up, and again when you place an order, you accept them.
    </p>

    <h2>1. Who we are</h2>
    <CompanyDetails />
    <p>
      "You" means the person signing up. If you sign up or buy on behalf of an organisation, you confirm you
      may bind it, and "you" includes the organisation.
    </p>

    <h2>2. Your account</h2>
    <ul>
      <li>You must be at least 16, or acting for a business.</li>
      <li>Give us a real email address you control. We verify it, and every login needs a code we send there.</li>
      <li>Keep your password secret and tell us straight away if you think someone else has used your account.</li>
      <li>
        An individual plan is for one person. Don't share your login. A team licence covers the members of
        the organisation that bought it.
      </li>
      <li>You're responsible for what happens under your account.</li>
    </ul>

    <h2>3. Plans and prices</h2>
    <p>
      The plans we offer, and what each costs <strong>including VAT</strong>, are shown on your account page
      before you order. The price you see there is the price you pay — there are no extra fees. We may change
      prices for future orders; a change never affects an order you've already placed.
    </p>
    <p>
      <strong>Invite codes.</strong> Every customer has a personal invite code. A friend who has never paid for a
      plan can use it for a discount on their first plan, and once that plan is paid the code's owner gets extra
      days of access. The reward is withdrawn if the friend's payment is refunded in full. A code can't be used on
      your own account, and we may stop a code, or a reward, that was obtained by abuse.
    </p>

    <h2>4. Ordering and paying</h2>
    <ul>
      <li>Placing an order creates an invoice. Nothing is charged automatically.</li>
      <li>
        You pay the invoice by bank transfer, using the invoice number as the payment reference (we match
        payments to invoices by it).
      </li>
      <li>
        Your plan starts once we've matched your payment. Payments are processed daily, so this can take up to
        one business day after the money reaches us — longer if a payment is unclear and we need to ask you.
      </li>
      <li>An order you haven't paid for gives no access, and you can cancel it at any time from your account.</li>
    </ul>

    <h2>5. No automatic renewal</h2>
    <p>
      Plans <strong>do not renew automatically</strong>. A plan with a fixed period ends on its end date. We
      send a reminder email shortly before (you can switch reminder emails off in your account, or with the link in the
      email), but we never charge you for a new period unless you place a new order. After a plan ends, access
      stays on for a {{ GRACE_PERIOD_DAYS }}-day grace period and is then switched off. Your account and data
      remain until you delete them, and you can renew by ordering again.
    </p>

    <h2>6. Cancelling and refunds</h2>
    <p>
      Because nothing renews, there's no subscription to cancel — you can simply let a plan end. Unpaid orders
      can be cancelled any time. Your {{ WITHDRAWAL_DAYS }}-day right to withdraw from a paid order, and when
      we refund, are set out in the <RouterLink to="/refunds">Refund Policy</RouterLink>.
    </p>

    <h2>7. Content and licence</h2>
    <p>
      The courses and everything in them belong to LoopCasts and its authors. While your plan is active you get
      a personal, non-exclusive, non-transferable licence to watch them for your own learning. You may not copy,
      download, re-upload, resell or share the content or your login, or use automated tools to scrape the site.
    </p>

    <h2>8. Acceptable use</h2>
    <p>
      Don't attack, overload or probe the site, try to get into other people's accounts, or use it for anything
      unlawful. We may switch off an account that does, after warning you where that's reasonable.
    </p>

    <h2>9. Availability and changes to the service</h2>
    <p>
      We run the service carefully, but we provide it on a best-effort basis and <strong>do not promise a
        particular level of uptime</strong>. There will be maintenance and occasional faults. If a team customer
      needs a guaranteed service level, we can agree one in writing. We keep improving the courses and may add,
      update or retire content. If we materially cut what your plan includes while it's running, you can ask for
      a proportional refund for the unused part.
    </p>

    <h2>10. Liability</h2>
    <p>
      Nothing in these terms limits liability that can't legally be limited — including for intent, fraud, gross
      negligence, or death or personal injury — or your mandatory rights as a consumer, including those about
      digital content that isn't as described.
    </p>
    <p>
      Subject to that, our total liability to you for everything arising from one event or series of related
      events is limited to the fees you paid us in the 12 months before it. For business customers, we are
      also not liable for indirect or consequential loss, lost profit, or loss of data or goodwill.
    </p>

    <h2>11. Ending the agreement</h2>
    <p>
      You can stop using LoopCasts and delete your account at any time. We may end the agreement if you
      materially breach these terms and don't fix it after we've asked you to, or immediately where the breach
      can't be fixed. If we end it for a reason other than your breach, we'll refund the unused part of what
      you paid.
    </p>

    <h2>12. Changes to these terms</h2>
    <p>
      If we make a material change, we'll email you at least 30 days before it takes effect. If you don't want
      to accept it, you can end your plan before then and get a proportional refund for the unused part. A
      change never applies retroactively to an order you already placed.
    </p>

    <h2>13. Data protection</h2>
    <p>
      How we handle personal data is in the <RouterLink to="/privacy">Privacy Policy</RouterLink>. For team
      licences, where we process the personal data of your members on your behalf, the
      <RouterLink to="/dpa">Data Processing Agreement</RouterLink> forms part of these terms.
    </p>

    <h2>14. Governing law and disputes</h2>
    <p>
      Belgian law applies. If you're a consumer, you keep the mandatory consumer protections of the country
      where you live and may bring a dispute before the courts there. For business customers, the courts of
      Ghent have jurisdiction. If you have a problem, write to us first — we'd like to fix it.
    </p>
  </LegalPage>
</template>
