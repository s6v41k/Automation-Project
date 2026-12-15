<script setup>
import { RouterLink } from "vue-router";
import LegalPage from "../../components/LegalPage.vue";
import { SUBPROCESSORS } from "../../config/company";
</script>

<template>
  <LegalPage title="Subprocessors">
    <p>
      A subprocessor is a company that processes personal data on our behalf. These are the ones we use. The
      list is kept in step with what the service actually does.
    </p>

    <table>
      <thead>
        <tr>
          <th>Company</th>
          <th>What for</th>
          <th>Data involved</th>
          <th>Where</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="sp in SUBPROCESSORS" :key="sp.name">
          <td>{{ sp.name }}</td>
          <td>{{ sp.purpose }}</td>
          <td>{{ sp.data }}</td>
          <td>{{ sp.location }}</td>
        </tr>
      </tbody>
    </table>

    <p>
      Our hosting and email-delivery providers will be added to this list when the production environment is
      set up, before launch.
    </p>

    <h2>Changes</h2>
    <p>
      Business customers covered by the <RouterLink to="/dpa">Data Processing Agreement</RouterLink> are told
      at least 30 days before we add or replace a subprocessor, and can object during that time.
    </p>
  </LegalPage>
</template>
