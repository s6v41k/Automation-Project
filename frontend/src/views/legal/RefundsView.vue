<script setup>
import { RouterLink } from "vue-router";
import LegalPage from "../../components/LegalPage.vue";
import { COMPANY, WITHDRAWAL_DAYS } from "../../config/company";
</script>

<template>
  <LegalPage title="Refund Policy">
    <h2>1. Cancel an order before you pay</h2>
    <p>
      An unpaid order costs nothing. Cancel it any time in the "Purchase history" section of your account —
      no reason needed, nothing to pay.
    </p>

    <h2>2. Your {{ WITHDRAWAL_DAYS }}-day right to withdraw (consumers)</h2>
    <p>
      If you're buying as a consumer, you can withdraw from a paid order within {{ WITHDRAWAL_DAYS }} days of
      placing it, without giving a reason. To do so, email
      <a :href="`mailto:${COMPANY.supportEmail}`">{{ COMPANY.supportEmail }}</a> with your invoice number and
      say you're withdrawing. Any clear statement works; you don't need a special form.
    </p>
    <p>
      When you place an order we ask you to confirm that you want access to start as soon as we've matched your
      payment, and you accept what that means for withdrawal:
    </p>
    <ul>
      <li>
        <strong>Plans with a period (monthly, yearly, team):</strong> if you withdraw after access has started,
        we refund the price minus an amount proportional to the days of access you've already had.
      </li>
      <li>
        <strong>One-off purchases (single):</strong> once we've started providing the digital content at your
        request, the right of withdrawal ends. If we haven't started yet (for example we haven't matched your
        payment), you get a full refund.
      </li>
    </ul>

    <h2>3. Business customers</h2>
    <p>
      The statutory withdrawal right is for consumers only. A business customer gets a refund if a written
      agreement says so, or if we fail to provide what was ordered.
    </p>

    <h2>4. Mistakes and problems</h2>
    <p>You'll get a full refund, including VAT, if:</p>
    <ul>
      <li>you paid twice, or paid the wrong amount;</li>
      <li>you paid an order that you had already cancelled;</li>
      <li>we couldn't give you the access you paid for.</li>
    </ul>
    <p>
      If a plan is seriously unavailable for a long time, or we materially reduce what it includes, you can ask
      for a proportional refund for the period affected.
    </p>

    <h2>5. How refunds are paid</h2>
    <p>
      We refund by bank transfer to the account the payment came from, as soon as possible and no later than
      {{ WITHDRAWAL_DAYS }} days after we accept your request or receive your withdrawal. Refunds include the VAT
      on the amount refunded.
    </p>

    <h2>6. Questions</h2>
    <p>
      Write to <a :href="`mailto:${COMPANY.supportEmail}`">{{ COMPANY.supportEmail }}</a>. The full terms are in
      the <RouterLink to="/terms">Terms of Service</RouterLink>.
    </p>
  </LegalPage>
</template>
