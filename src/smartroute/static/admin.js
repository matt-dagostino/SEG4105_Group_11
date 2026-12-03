let selectedCaseId = null;
let lastCases = [];

function token() {
  return document.getElementById("token").value.trim();
}

function actor() {
  return document.getElementById("actor").value.trim() || "admin@smartroute.local";
}

function currentFilters() {
  return {
    status: document.getElementById("filterStatus").value,
    destination: document.getElementById("filterDestination").value,
    q: document.getElementById("filterQuery").value.trim(),
  };
}

function casesUrl(base) {
  const filters = currentFilters();
  const params = new URLSearchParams();
  if (filters.status) params.set("status", filters.status);
  if (filters.destination) params.set("destination", filters.destination);
  if (filters.q) params.set("q", filters.q);
  const query = params.toString();
  return query ? `${base}?${query}` : base;
}

function authHeaders(json = false) {
  const headers = { "X-Admin-Token": token() };
  if (json) headers["Content-Type"] = "application/json";
  return headers;
}

function showLifecycleMessage(ok, text) {
  const box = document.getElementById("lifecycleResult");
  box.hidden = false;
  box.className = ok ? "state-box" : "state-box error";
  box.textContent = text;
}

function showReplyMessage(ok, text) {
  const box = document.getElementById("replyResult");
  box.hidden = false;
  box.className = ok ? "state-box" : "state-box error";
  box.textContent = text;
}

function renderThread(history) {
  if (!history || !history.length) {
    return `<div class="state-box">No conversation turns were stored for this case.</div>`;
  }
  return `<div class="thread">${history
    .map((turn) => {
      const role = turn.role || "system";
      return `
        <article class="msg ${escapeHtml(role)}">
          <div class="msg-top">
            <span class="msg-speaker">${escapeHtml(speakerLabel(role))}</span>
            <span class="msg-time">${escapeHtml(formatWhen(turn.created_at))}</span>
          </div>
          <p class="msg-body">${escapeHtml(turn.body_redacted || "")}</p>
        </article>
      `;
    })
    .join("")}</div>`;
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

function paintList(cases) {
  lastCases = cases;
  const list = document.getElementById("caseList");
  if (!cases.length) {
    list.innerHTML = `<div class="state-box">No cases match these filters.</div>`;
    return;
  }
  list.innerHTML = cases.map(renderCaseRow).join("");
  list.querySelectorAll(".case-row").forEach((row) => {
    row.addEventListener("click", () => showCase(row.dataset.caseId));
  });
}

async function loadCases({ keepSelection = true } = {}) {
  const list = document.getElementById("caseList");
  list.innerHTML = `<div class="state-box">Loading cases…</div>`;
  let response = await fetch(casesUrl("/api/admin/cases"), {
    headers: token() ? { "X-Admin-Token": token() } : {},
  });
  if (!response.ok) {
    response = await fetch(casesUrl("/api/cases"));
  }
  const payload = await response.json();
  if (!response.ok) {
    list.innerHTML = `<div class="state-box error">${escapeHtml(payload.error || "unauthorized")}</div>`;
    return;
  }
  paintList(payload.cases || []);
  if (keepSelection && selectedCaseId) {
    const stillThere = (payload.cases || []).some((item) => item.case_id === selectedCaseId);
    if (stillThere) await showCase(selectedCaseId, { reloadList: false });
    else clearSelection();
  }
}

function clearSelection() {
  selectedCaseId = null;
  document.getElementById("overrideCase").value = "";
  document.getElementById("lifecycleActions").hidden = true;
  document.getElementById("lifecycleResult").hidden = true;
  document.getElementById("replyForm").hidden = true;
  document.getElementById("replyResult").hidden = true;
  document.getElementById("replyMessage").value = "";
  document.getElementById("detail").innerHTML =
    `<p class="detail-empty">Select a case to reply, update its status, delete it, or override the destination.</p>`;
  paintList(lastCases);
}

async function showCase(caseId, { reloadList = true } = {}) {
  selectedCaseId = caseId;
  document.getElementById("overrideCase").value = caseId;
  document.getElementById("lifecycleActions").hidden = false;
  document.getElementById("lifecycleResult").hidden = true;
  document.getElementById("replyForm").hidden = false;
  document.getElementById("replyResult").hidden = true;
  if (reloadList) paintList(lastCases);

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

  const owner = payload.owner || ownerLabel(payload.destination);
  const intent = payload.intent || "—";
  const receipt = payload.receipt;
  const overrideHistory = (payload.overrides || [])
    .map((item) => {
      const from = ownerLabel(item.previous_owner || item.previous_destination) || "none";
      const to = ownerLabel(item.new_owner || item.new_destination) || "—";
      return `<li><span class="mono">${escapeHtml(formatWhen(item.created_at))}</span> — ${escapeHtml(from)} → ${escapeHtml(to)} (${escapeHtml(item.actor || "admin")}): ${escapeHtml(item.reason || "")}</li>`;
    })
    .join("");

  detail.innerHTML = `
    <header class="detail-header">
      <h3 class="detail-subject">${escapeHtml(payload.subject || subjectFromCase(payload))}</h3>
      <div class="detail-id-row">
        <span class="mono">${escapeHtml(payload.case_id)}</span>
        <span class="pill pill-${escapeHtml(payload.status || "open")}">${escapeHtml(statusLabel(payload.status))}</span>
        <span>Created ${escapeHtml(formatWhen(payload.created_at))}</span>
      </div>
    </header>
    <p class="section-label">Classification</p>
    <p class="question-block">
      Intent: <strong>${escapeHtml(intent)}</strong>
      ${owner ? ` · Owner: <strong>${escapeHtml(owner)}</strong>` : ""}
      ${destinationLabel(payload.destination) ? ` · Queue: <strong>${escapeHtml(destinationLabel(payload.destination))}</strong>` : ""}
    </p>
    <p class="section-label">Customer question</p>
    <p class="question-block">${escapeHtml(payload.question || "No question stored.")}</p>
    <div class="routing-callout">
      <strong>Why it was routed</strong>
      ${escapeHtml(explainRouting(payload))}
    </div>
    ${
      receipt
        ? `<p class="section-label">Latest receipt</p>
           <p class="question-block">${escapeHtml(receipt.status || "—")} · ${escapeHtml(receipt.remote_id || "no remote id")} · attempt ${escapeHtml(String(receipt.attempt || 1))}${receipt.handoff_ms != null ? ` · ${escapeHtml(String(receipt.handoff_ms))} ms` : ""}</p>`
        : ""
    }
    ${
      overrideHistory
        ? `<p class="section-label">Override history</p><ul class="question-block">${overrideHistory}</ul>`
        : ""
    }
    <p class="section-label">Conversation</p>
    ${renderThread(payload.history)}
    ${renderQualification(payload)}
    <details class="tech-details">
      <summary>Technical details</summary>
      <pre>${escapeHtml(JSON.stringify(payload, null, 2))}</pre>
    </details>
  `;
}

async function sendReply(event) {
  event.preventDefault();
  const result = document.getElementById("replyResult");
  const message = document.getElementById("replyMessage").value.trim();
  if (!selectedCaseId) {
    showReplyMessage(false, "Select a case first.");
    return;
  }
  if (!token()) {
    showReplyMessage(false, "Enter an admin token to send a reply.");
    return;
  }
  if (!message) {
    showReplyMessage(false, "Write a reply message first.");
    return;
  }

  const response = await fetch(
    `/api/admin/cases/${encodeURIComponent(selectedCaseId)}/reply`,
    {
      method: "POST",
      headers: authHeaders(true),
      body: JSON.stringify({ message, actor: actor() }),
    }
  );
  const payload = await response.json();
  if (!response.ok) {
    showReplyMessage(false, payload.error || "Reply failed");
    return;
  }
  document.getElementById("replyMessage").value = "";
  showReplyMessage(true, "Reply sent.");
  await loadCases({ keepSelection: true });
  result.hidden = false;
}

async function setStatus(status) {
  if (!selectedCaseId) {
    showLifecycleMessage(false, "Select a case first.");
    return;
  }
  if (!token()) {
    showLifecycleMessage(false, "Enter an admin token to change case status.");
    return;
  }
  const response = await fetch(
    `/api/admin/cases/${encodeURIComponent(selectedCaseId)}/status`,
    {
      method: "POST",
      headers: authHeaders(true),
      body: JSON.stringify({ status, actor: actor() }),
    }
  );
  const payload = await response.json();
  if (!response.ok) {
    showLifecycleMessage(false, payload.error || `Failed to mark ${status}`);
    return;
  }
  showLifecycleMessage(true, `Case marked ${status}.`);
  await loadCases({ keepSelection: true });
}

async function deleteSelectedCase() {
  if (!selectedCaseId) {
    showLifecycleMessage(false, "Select a case first.");
    return;
  }
  if (!token()) {
    showLifecycleMessage(false, "Enter an admin token to delete a case.");
    return;
  }
  const caseId = selectedCaseId;
  const confirmed = window.confirm(
    `Permanently delete ${caseId}? This cannot be undone.`
  );
  if (!confirmed) return;

  const response = await fetch(`/api/admin/cases/${encodeURIComponent(caseId)}`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  const payload = await response.json();
  if (!response.ok) {
    showLifecycleMessage(false, payload.error || "Delete failed");
    return;
  }
  selectedCaseId = null;
  document.getElementById("overrideCase").value = "";
  document.getElementById("lifecycleActions").hidden = true;
  document.getElementById("replyForm").hidden = true;
  document.getElementById("detail").innerHTML =
    `<p class="detail-empty">Deleted ${escapeHtml(caseId)}. Select another case, or adjust filters.</p>`;
  showLifecycleMessage(true, `Deleted ${caseId}.`);
  await loadCases({ keepSelection: false });
}

document.getElementById("refreshBtn").addEventListener("click", () => loadCases());
document.getElementById("filterForm").addEventListener("submit", (event) => {
  event.preventDefault();
  loadCases({ keepSelection: true });
});
document.getElementById("clearFilters").addEventListener("click", () => {
  document.getElementById("filterStatus").value = "";
  document.getElementById("filterDestination").value = "";
  document.getElementById("filterQuery").value = "";
  loadCases({ keepSelection: true });
});
document.getElementById("replyForm").addEventListener("submit", sendReply);
document.getElementById("resolveBtn").addEventListener("click", () => setStatus("resolved"));
document.getElementById("completeBtn").addEventListener("click", () => setStatus("completed"));
document.getElementById("deleteBtn").addEventListener("click", deleteSelectedCase);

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
    headers: authHeaders(true),
    body: JSON.stringify({
      new_destination: document.getElementById("newDestination").value,
      reason: document.getElementById("reason").value,
      actor: actor(),
    }),
  });
  const payload = await response.json();
  result.hidden = false;
  result.className = response.ok ? "state-box" : "state-box error";
  result.textContent = response.ok
    ? `Override applied: ${payload.previous_owner || payload.previous_destination || "none"} → ${payload.new_owner || payload.new_destination}`
    : payload.error || `Override failed (${response.status})`;
  if (response.ok) {
    await loadCases({ keepSelection: true });
  }
});

async function loadPerformanceReport() {
  const box = document.getElementById("performanceReport");
  box.className = "state-box";
  box.textContent = "Loading report…";
  const response = await fetch("/api/admin/report", {
    headers: token() ? { "X-Admin-Token": token() } : {},
  });
  const payload = await response.json();
  if (!response.ok) {
    box.className = "state-box error";
    box.textContent = payload.error || "Unable to load report";
    return;
  }
  const fmt = (obj) =>
    Object.entries(obj || {})
      .map(([key, value]) => `${key}: ${value}`)
      .join(" · ") || "none";
  box.innerHTML = `
    <p><strong>${escapeHtml(String(payload.inquiries || 0))}</strong> inquiries ·
       <strong>${escapeHtml(String(payload.faqs || 0))}</strong> FAQs ·
       <strong>${escapeHtml(String(payload.overrides || 0))}</strong> overrides</p>
    <p>Intent — ${escapeHtml(fmt(payload.by_intent))}</p>
    <p>Destination — ${escapeHtml(fmt(payload.by_destination))}</p>
    <p>Status — ${escapeHtml(fmt(payload.by_status))}</p>
    <p>Receipts — acknowledged: ${escapeHtml(String((payload.receipts || {}).acknowledged || 0))},
       other: ${escapeHtml(String((payload.receipts || {}).other || 0))}</p>
    <p class="case-time">Generated ${escapeHtml(formatWhen(payload.generated_at))}</p>
  `;
}

document.getElementById("reportBtn").addEventListener("click", loadPerformanceReport);

loadHealth();
loadCases({ keepSelection: false });
loadPerformanceReport();
