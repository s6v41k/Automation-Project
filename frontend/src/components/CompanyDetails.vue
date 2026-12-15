<script setup>
import { COMPANY } from "../config/company";

defineProps({
  // Which contact address to print: "privacyEmail" or "supportEmail".
  contact: { type: String, default: "supportEmail" },
});
</script>

<template>
  <p>
    <strong>{{ COMPANY.name }}</strong>, {{ COMPANY.location }}.
    <template v-if="COMPANY.address">{{ COMPANY.address }}. </template>
    <template v-if="COMPANY.companyNumber">Company number {{ COMPANY.companyNumber }}. </template>
    <template v-if="COMPANY.vatNumber">VAT {{ COMPANY.vatNumber }}. </template>
    Contact: <a :href="`mailto:${COMPANY[contact]}`">{{ COMPANY[contact] }}</a>.
  </p>
</template>
