let selectedCaseId = null;

function token() {
  return document.getElementById("token").value.trim();
}

function renderCaseRow(item) {
  const selected = item.case_id === selectedCaseId ? " is-selected" : "";
  const dest = destinationLabel(item.destination);
  return `
    <button type="button" class="case-row${selected}" data-case-id="${escapeHtml(item.case_id)}">
      <div class="case-row-main">
        <p class="case-subject">${escapeHtml(subjectFromCase(item))}</p>
        <p class="case-meta-line">
          <span class="mono">${escapeHtml(item.case_id)}</span>
          ${dest ? `<span>${escapeHtml(dest)}</span>` : ""}
        </p>
      </div>
      <div class="case-row-side">
        <span class="pill pill-${escapeHtml(item.status || "open")}">${escapeHtml(statusLabel(item.status))}</span>
        <span class="case-time">${escapeHtml(formatWhen(item.updated_at || item.created_at))}</span>
      </div>
    </button>
  `;
}

async function loadCases() {
  const list = document.getElementById("caseList");
  list.innerHTML = `<div class="state-box">Loading cases…</div>`;
  let response = await fetch("/api/cases");
  if (!response.ok && token()) {
    response = await fetch("/api/admin/cases", {
      headers: { "X-Admin-Token": token() },
    });
  }
  const payload = await response.json();
  if (!response.ok) {
    list.innerHTML = `<div class="state-box error">${escapeHtml(payload.error || "unauthorized")}</div>`;
    return;
  }
  const cases = payload.cases || [];
  if (!cases.length) {
    list.innerHTML = `<div class="state-box">No cases yet.</div>`;
    return;
  }
  list.innerHTML = cases.map(renderCaseRow).join("");
  list.querySelectorAll(".case-row").forEach((row) => {
    row.addEventListener("click", () => showCase(row.dataset.caseId));
  });
}

async function showCase(caseId) {
  selectedCaseId = caseId;
  document.getElementById("overrideCase").value = caseId;
  await loadCases();
  const detail = document.getElementById("detail");
  detail.innerHTML = `<div class="state-box">Loading case…</div>`;

  let response = await fetch(`/api/cases/${encodeURIComponent(caseId)}`);
  if (!response.ok && token()) {
    response = await fetch(`/api/admin/cases/${encodeURIComponent(caseId)}`, {
      headers: { "X-Admin-Token": token() },
    });
  }
  const payload = await response.json();
  if (!response.ok) {
    detail.innerHTML = `<div class="state-box error">${escapeHtml(payload.error || "Unable to load case")}</div>`;
    return;
  }

  detail.innerHTML = `
    <header class="detail-header">
      <h3 class="detail-subject">${escapeHtml(payload.subject || subjectFromCase(payload))}</h3>
      <div class="detail-id-row">
        <span class="mono">${escapeHtml(payload.case_id)}</span>
        <span class="pill pill-${escapeHtml(payload.status || "open")}">${escapeHtml(statusLabel(payload.status))}</span>
        <span>Created ${escapeHtml(formatWhen(payload.created_at))}</span>
      </div>
    </header>
    <p class="section-label">Customer question</p>
    <p class="question-block">${escapeHtml(payload.question || "No question stored.")}</p>
    <div class="routing-callout">
      <strong>Why it was routed</strong>
      ${escapeHtml(explainRouting(payload))}
    </div>
    <details class="tech-details">
      <summary>Technical details</summary>
      <pre>${escapeHtml(JSON.stringify(payload, null, 2))}</pre>
    </details>
  `;
}

document.getElementById("refreshBtn").addEventListener("click", loadCases);

document.getElementById("overrideForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const caseId = document.getElementById("overrideCase").value;
  const result = document.getElementById("overrideResult");
  if (!caseId) {
    result.hidden = false;
    result.className = "state-box error";
    result.textContent = "Select a case first.";
    return;
  }
  if (!token()) {
    result.hidden = false;
    result.className = "state-box error";
    result.textContent = "Enter an admin token to apply an override.";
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
  result.hidden = false;
  result.className = response.ok ? "state-box" : "state-box error";
  result.textContent = response.ok
    ? `Override applied: ${payload.previous_destination || "none"} → ${payload.new_destination}`
    : payload.error || `Override failed (${response.status})`;
  if (response.ok) {
    await showCase(caseId);
  }
});

loadHealth();
loadCases();
