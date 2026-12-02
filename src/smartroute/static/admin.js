function token() {
  return document.getElementById("token").value.trim();
}

async function refreshProvider() {
  const health = await fetch("/health").then((r) => r.json());
  document.getElementById("providerBadge").textContent =
    `provider: ${health.provider_mode || "mock"}`;
}

async function loadCases() {
  const response = await fetch("/api/admin/cases", {
    headers: { "X-Admin-Token": token() },
  });
  const payload = await response.json();
  const list = document.getElementById("caseList");
  list.innerHTML = "";
  if (!response.ok) {
    list.textContent = payload.error || "unauthorized";
    return;
  }
  (payload.cases || []).forEach((item) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "case-btn";
    btn.textContent = `${item.case_id} · ${item.intent} · ${item.status || "n/a"} · ${item.destination || "none"}`;
    btn.addEventListener("click", () => showCase(item.case_id));
    list.appendChild(btn);
  });
}

async function showCase(caseId) {
  document.getElementById("overrideCase").value = caseId;
  const response = await fetch(`/api/admin/cases/${encodeURIComponent(caseId)}`, {
    headers: { "X-Admin-Token": token() },
  });
  const payload = await response.json();
  document.getElementById("detail").textContent = JSON.stringify(payload, null, 2);
}

document.getElementById("refreshBtn").addEventListener("click", loadCases);

document.getElementById("overrideForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const caseId = document.getElementById("overrideCase").value;
  if (!caseId) {
    alert("Select a case first");
    return;
  }
  const response = await fetch(`/api/admin/cases/${encodeURIComponent(caseId)}/override`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Admin-Token": token(),
    },
    body: JSON.stringify({
      new_destination: document.getElementById("newDestination").value,
      reason: document.getElementById("reason").value,
      actor: document.getElementById("actor").value,
    }),
  });
  const payload = await response.json();
  document.getElementById("overrideResult").textContent = JSON.stringify(
    { status: response.status, body: payload },
    null,
    2
  );
  if (response.ok) {
    await showCase(caseId);
    await loadCases();
  }
});

refreshProvider();
