<script setup>
import { RouterLink } from "vue-router";
import LegalPage from "../../components/LegalPage.vue";
</script>

<template>
  <LegalPage title="Cookie Policy">
    <p>
      <strong>LoopCasts doesn't set any cookies.</strong> To keep the site working we do store a few small
      items in your browser's own storage, listed below. All of them are strictly necessary, so the law doesn't
      require your consent for them — we're just telling you what they are.
    </p>

    <h2>What we store</h2>
    <table>
      <thead>
        <tr>
          <th>Name</th>
          <th>Where</th>
          <th>What it does</th>
          <th>How long</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><code>loopcasts_token</code></td>
          <td>Session storage</td>
          <td>Keeps you logged in while you use the site</td>
          <td>Until you close the tab or log out; the login itself expires after 60 minutes</td>
        </tr>
        <tr>
          <td><code>loopcasts_notice_v1</code></td>
          <td>Local storage</td>
          <td>Remembers that you've seen the notice at the bottom of the page, so we don't show it again</td>
          <td>Until you clear your browser data</td>
        </tr>
        <tr>
          <td><code>loopcasts_ops_key</code></td>
          <td>Session storage</td>
          <td>Staff only: keeps the internal dashboard unlocked</td>
          <td>Until the tab is closed</td>
        </tr>
      </tbody>
    </table>

    <h2>What we don't use</h2>
    <ul>
      <li>No analytics, advertising or tracking cookies, and no social-media pixels.</li>
      <li>No third-party scripts or embeds, and no fonts loaded from another company's servers.</li>
    </ul>

    <h2>If that changes</h2>
    <p>
      If we ever add anything that isn't strictly necessary — analytics, for example — we'll ask for your
      consent first, it will stay off until you agree, and you'll be able to change your mind at any time.
    </p>

    <h2>More</h2>
    <p>
      How we handle personal data in general is in the <RouterLink to="/privacy">Privacy Policy</RouterLink>.
    </p>
  </LegalPage>
</template>
