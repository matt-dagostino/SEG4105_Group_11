async function refreshProvider() {
  const health = await fetch("/health").then((r) => r.json());
  const badge = document.getElementById("providerBadge");
  badge.textContent = `provider: ${health.provider_mode || "mock"}`;
}

function appendBubble(role, text) {
  const thread = document.getElementById("thread");
  const div = document.createElement("div");
  div.className = `bubble ${role}`;
  div.textContent = `${role}: ${text}`;
  thread.appendChild(div);
}

async function refreshCase(caseId) {
  if (!caseId) return;
  const detail = await fetch(`/api/cases/${encodeURIComponent(caseId)}`).then((r) => r.json());
  document.getElementById("caseView").textContent = JSON.stringify(
    {
      case_id: detail.case_id,
      intent: detail.intent,
      status: detail.status,
      source: detail.source,
      destination: detail.destination,
      qualification: detail.qualification,
      provider_mode: detail.provider_mode,
    },
    null,
    2
  );
  const thread = document.getElementById("thread");
  thread.innerHTML = "";
  (detail.history || []).forEach((turn) => appendBubble(turn.role, turn.body_redacted));
}

document.getElementById("chatForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const body = {
    case_id: document.getElementById("case_id").value || null,
    message: document.getElementById("message").value,
    budget: document.getElementById("budget").value
      ? Number(document.getElementById("budget").value)
      : null,
    company_size: document.getElementById("company_size").value
      ? Number(document.getElementById("company_size").value)
      : null,
    urgency: document.getElementById("urgency").value || null,
    contact: document.getElementById("contact").value || null,
  };
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const payload = await response.json();
  if (!response.ok) {
    alert(payload.error || "request failed");
    return;
  }
  document.getElementById("case_id").value = payload.case_id;
  document.getElementById("message").value = "";
  await refreshCase(payload.case_id);
});

refreshProvider();
