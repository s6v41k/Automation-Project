// Who we are, shown in the footer and on the legal pages. One place to edit.
//
// BEFORE LAUNCH: fill in `address`, `companyNumber` and `vatNumber` below —
// real registration details can't be invented. The legal pages only print the
// ones that are set, so nothing shows as "undefined" in the meantime.
export const COMPANY = {
  name: "LoopCasts BV",
  location: "Ghent, Belgium",
  address: null,
  companyNumber: null, // Belgian enterprise number (KBO/BCE)
  vatNumber: null,
  supportEmail: "support@loopcasts.example",
  privacyEmail: "privacy@loopcasts.example",
};

// Shown as "Last updated" on every legal page, and recorded against the
// account at signup. Keep LEGAL_VERSION identical to TERMS_VERSION in
// backend/app/config.py, and bump both together on any material change.
export const LEGAL_VERSION = "2026-12-19";
export const LEGAL_UPDATED = "19 December 2026";

export const WITHDRAWAL_DAYS = 14;
// Days after a plan ends before access is switched off. Mirrors
// GRACE_PERIOD_DAYS in backend/app/config.py.
export const GRACE_PERIOD_DAYS = 5;

// Companies that process personal data on our behalf. Add a row here and it
// appears on /subprocessors — and business customers under the DPA must be
// told at least 30 days before a new one starts.
export const SUBPROCESSORS = [
  {
    name: "Google LLC (Gemini API)",
    purpose: "AI-assisted matching of incoming bank payments to our invoices, and answering questions typed into the help assistant",
    data: "Bank-payment details (date, amount, payer name, payment reference) and the open invoices a payment might belong to (invoice number, date, amount). For the assistant: the text of the question and the earlier messages of that chat. No account data is attached. No passwords, login data or course-usage data.",
    location: "Google data centres; may include countries outside the EEA",
  },
  {
    name: "Stripe Payments Europe, Ltd.",
    purpose: "Taking card payments, only for customers who choose to pay by card",
    data: "Your email address, the amount, the plan and invoice number, and the card details you type on Stripe's own payment page. We never see or store the card details. We receive only the result of the payment.",
    location: "Ireland and other Stripe locations; transfers outside the EEA rely on Stripe's standard contractual clauses",
  },
];

export const LEGAL_LINKS = [
  { to: "/terms", label: "Terms of Service" },
  { to: "/privacy", label: "Privacy Policy" },
  { to: "/cookies", label: "Cookie Policy" },
  { to: "/refunds", label: "Refund Policy" },
  { to: "/subprocessors", label: "Subprocessors" },
  { to: "/dpa", label: "Data Processing Agreement" },
];
