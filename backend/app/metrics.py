from prometheus_client import Counter, Gauge

# Business-level metrics for the subscription-lifecycle automation (Phase 4
# n8n workflow), on top of the generic HTTP metrics the instrumentator adds
# in main.py. These are what the Grafana dashboard actually plots.

accounts_deactivated_total = Counter(
    "loopcasts_accounts_deactivated_total",
    "Accounts deactivated by the lapsed-account automation",
)
accounts_reactivated_total = Counter(
    "loopcasts_accounts_reactivated_total",
    "Accounts reactivated after a late payment was matched",
)
payments_matched_total = Counter(
    "loopcasts_payments_matched_total",
    "Bank payments matched to an invoice",
    ["source"],
)

accounts_expiring_gauge = Gauge(
    "loopcasts_accounts_expiring",
    "Accounts currently within the renewal-reminder window",
)
accounts_lapsed_gauge = Gauge(
    "loopcasts_accounts_lapsed",
    "Accounts currently past the grace period and awaiting deactivation",
)
payments_unmatched_gauge = Gauge(
    "loopcasts_payments_unmatched",
    "Bank transactions not yet matched to an invoice",
)
