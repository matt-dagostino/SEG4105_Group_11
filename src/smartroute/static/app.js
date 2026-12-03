/* Shared SmartRoute UI helpers — vanilla JS, no framework. */

const STATUS_LABELS = {
  open: "Open",
  answered: "Answered",
  qualifying: "Qualifying",
  routed: "Routed",
  review: "In review",
  taken_over: "Taken over",
  resolved: "Resolved",
  completed: "Completed",
  error: "Needs retry",
};

const DESTINATION_LABELS = {
  crm: "CRM",
  helpdesk: "Support",
  review_queue: "Human review",
};

const OWNER_LABELS = {
  crm: "Sales representative",
  helpdesk: "Support agent",
  review_queue: "Human review queue",
};

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatWhen(iso) {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return String(iso);
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function statusLabel(status) {
  if (!status) return "Unknown";
  return STATUS_LABELS[status] || status;
}

function destinationLabel(destination) {
  if (!destination) return null;
  return DESTINATION_LABELS[destination] || destination;
}

function ownerLabel(destinationOrOwner) {
  if (!destinationOrOwner) return null;
  return (
    OWNER_LABELS[destinationOrOwner] ||
    destinationOrOwner
  );
}

function speakerLabel(role) {
  if (role === "customer") return "Customer";
  if (role === "assistant") return "SmartRoute";
  if (role === "admin") return "Admin";
  if (role === "system") return "System";
  return role || "Unknown";
}

function explainRouting(detail) {
  const reason = detail.routing_reason || "";
  const destination = destinationLabel(detail.destination);
  const map = {
    unsupported_faq_no_approved_answer:
      "Sent to Support because no approved FAQ answered the customer’s question.",
    unsupported_faq_high_value_buyer:
      "Sent to Support, and flagged for Sales because the message included a budget.",
    sales_qualification: "Kept with Sales while qualification details are collected.",
    qualified_crm_lead: "Sent to CRM because the sales lead was fully qualified.",
    ambiguous_intent: "Sent to human review because the request was ambiguous.",
    grounded_faq: "Answered from approved FAQ material — no support case opened.",
    crm_handoff_failed: "CRM handoff did not acknowledge; no lead was filed.",
  };
  if (map[reason]) return map[reason];
  if (destination && detail.status) {
    return `Routed to ${destination} (${statusLabel(detail.status)}).`;
  }
  if (detail.status) return `Current status: ${statusLabel(detail.status)}.`;
  return "Routing details are not available for this record.";
}

function renderQualification(detail) {
  const qual = detail.qualification;
  if (!qual) return "";
  const missing = qual.missing_fields || [];
  const hasValue =
    qual.budget != null ||
    qual.company_size != null ||
    qual.urgency ||
    qual.contact_on_file ||
    missing.length ||
    detail.intent === "sales";
  if (!hasValue) return "";
  const contact = qual.contact_on_file ? "Yes" : "No";
  const rows = [
    ["Budget", qual.budget != null ? String(qual.budget) : "—"],
    ["Company size", qual.company_size != null ? String(qual.company_size) : "—"],
    ["Urgency", qual.urgency || "—"],
    ["Contact on file", contact],
    ["Still needed", missing.length ? missing.join(", ") : "None"],
  ];
  return `
    <p class="section-label">Lead details for sales</p>
    <dl class="meta-grid">
      ${rows
        .map(
          ([label, value]) => `
        <div class="meta-item">
          <dt>${escapeHtml(label)}</dt>
          <dd>${escapeHtml(value)}</dd>
        </div>`
        )
        .join("")}
    </dl>
  `;
}

function subjectFromCase(item) {
  if (item.subject) return item.subject;
  if (item.question) {
    const text = item.question.trim();
    return text.length > 72 ? `${text.slice(0, 69).trim()}…` : text;
  }
  return `Case ${item.case_id || "unknown"}`;
}

async function loadHealth(badgeId = "providerBadge") {
  try {
    const health = await fetch("/health").then((r) => r.json());
    const badge = document.getElementById(badgeId);
    if (badge) {
      badge.textContent = health.provider_mode || "mock";
    }
    return health;
  } catch (_err) {
    return null;
  }
}

function setActiveNav() {
  const path = window.location.pathname.replace(/\/$/, "") || "/";
  document.querySelectorAll("[data-nav]").forEach((link) => {
    const target = link.getAttribute("data-nav");
    const active =
      (target === "/ui" && (path === "/" || path === "/ui")) ||
      path === target;
    link.classList.toggle("is-active", active);
    if (active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
}

document.addEventListener("DOMContentLoaded", setActiveNav);
