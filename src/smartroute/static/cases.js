let selectedCaseId = null;
let lastCases = [];
let focusMode = false;

function urlParams() {
  return new URLSearchParams(window.location.search);
}

function selectedCaseFromUrl() {
  return urlParams().get("case");
}

function focusFromUrl() {
  return urlParams().get("focus") === "1";
}

function setUrlCase(caseId, { focus = focusMode } = {}) {
  const params = new URLSearchParams();
  if (caseId) params.set("case", caseId);
  if (caseId && focus) params.set("focus", "1");
  const query = params.toString();
  window.history.replaceState({}, "", `${window.location.pathname}${query ? `?${query}` : ""}`);
}

function setFocusMode(enabled) {
  focusMode = Boolean(enabled);
  const workspace = document.getElementById("workspace");
  const inbox = document.getElementById("inboxPanel");
  if (workspace) workspace.classList.toggle("is-focus", focusMode);
  if (inbox) inbox.hidden = focusMode;
  document.body.classList.toggle("is-case-focus", focusMode);
}

function renderListState(html) {
  document.getElementById("caseList").innerHTML = html;
}

function renderCaseRow(item) {
  const selected = item.case_id === selectedCaseId ? " is-selected" : "";
  const dest = destinationLabel(item.destination);
  const when = formatWhen(item.updated_at || item.created_at);
  return `
    <button
      type="button"
      class="case-row${selected}"
      data-case-id="${escapeHtml(item.case_id)}"
      aria-pressed="${item.case_id === selectedCaseId ? "true" : "false"}"
    >
      <div class="case-row-main">
        <p class="case-subject">${escapeHtml(subjectFromCase(item))}</p>
        <p class="case-meta-line">
          <span class="mono">${escapeHtml(item.case_id)}</span>
          ${dest ? `<span>${escapeHtml(dest)}</span>` : ""}
        </p>
      </div>
      <div class="case-row-side">
        <span class="pill pill-${escapeHtml(item.status || "open")}">${escapeHtml(statusLabel(item.status))}</span>
        <span class="case-time">${escapeHtml(when)}</span>
      </div>
    </button>
  `;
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

function renderMeta(detail) {
  const items = [
    ["Destination", destinationLabel(detail.destination) || "—"],
    ["Owner", detail.owner || destinationLabel(detail.destination) || "—"],
    ["Intent", detail.intent || "—"],
    ["Source", detail.source || "—"],
    ["Provider", detail.provider_mode || "—"],
    ["Updated", formatWhen(detail.updated_at)],
  ];
  const receipt = (detail.receipts || []).slice(-1)[0];
  if (receipt) {
    items.push([
      "Latest receipt",
      `${receipt.status || "—"}${receipt.remote_id ? ` · ${receipt.remote_id}` : ""}`,
    ]);
    if (receipt.handoff_ms != null) {
      items.push(["Handoff time", `${receipt.handoff_ms} ms`]);
    }
  }
  return `
    <dl class="meta-grid">
      ${items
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

function detailHeading(detail) {
  const question = (detail.question || "").trim();
  if (question && question.length <= 140) return question;
  return detail.subject || subjectFromCase(detail);
}

function clearSelection() {
  selectedCaseId = null;
  setFocusMode(false);
  setUrlCase(null, { focus: false });
  if (!lastCases.length) {
    loadCases();
    return;
  }
  paintList(lastCases);
  document.getElementById("detail").innerHTML =
    `<p class="detail-empty">Select a case from the inbox to review it.</p>`;
}

function renderDetail(detail) {
  const question = detail.question || "No customer question was stored for this case.";
  const root = document.getElementById("detail");
  const backLabel = focusMode ? "← All cases" : "← Back to inbox";
  root.innerHTML = `
    <div class="detail-actions">
      <button type="button" class="btn btn-ghost btn-sm" id="backToList">${backLabel}</button>
      ${focusMode ? `<a class="btn btn-ghost btn-sm" href="/ui">← Back to chat</a>` : ""}
    </div>
    <header class="detail-header">
      <h3 class="detail-subject">${escapeHtml(detailHeading(detail))}</h3>
      <div class="detail-id-row">
        <span class="mono">${escapeHtml(detail.case_id)}</span>
        <span class="pill pill-${escapeHtml(detail.status || "open")}">${escapeHtml(statusLabel(detail.status))}</span>
        <span>Created ${escapeHtml(formatWhen(detail.created_at))}</span>
      </div>
    </header>

    <p class="section-label">Customer question</p>
    <p class="question-block">${escapeHtml(question)}</p>

    <div class="routing-callout" role="note">
      <strong>Why it was routed</strong>
      ${escapeHtml(explainRouting(detail))}
    </div>

    <p class="section-label">Conversation</p>
    ${renderThread(detail.history)}

    ${renderQualification(detail)}
    ${renderMeta(detail)}

    <details class="tech-details">
      <summary>Technical details</summary>
      <pre>${escapeHtml(JSON.stringify(detail, null, 2))}</pre>
    </details>
  `;

  document.getElementById("backToList").addEventListener("click", () => {
    if (focusMode) {
      window.location.href = "/cases";
      return;
    }
    clearSelection();
    window.scrollTo({ top: 0, behavior: "smooth" });
  });
}

async function showCase(caseId, { scrollRow = true, focus = false } = {}) {
  selectedCaseId = caseId;
  setFocusMode(focus);
  setUrlCase(caseId, { focus });
  if (!focus) paintList(lastCases);

  const detailRoot = document.getElementById("detail");
  detailRoot.innerHTML = `<div class="state-box">Loading case…</div>`;

  try {
    const response = await fetch(`/api/cases/${encodeURIComponent(caseId)}`);
    const payload = await response.json();
    if (!response.ok) {
      detailRoot.innerHTML = `<div class="state-box error">${escapeHtml(payload.error || "Unable to load case.")}</div>`;
      return;
    }
    renderDetail(payload);
    if (!focus && window.matchMedia("(max-width: 900px)").matches) {
      const top = detailRoot.getBoundingClientRect().top + window.scrollY - 16;
      window.scrollTo({ top, behavior: "smooth" });
    }
    if (scrollRow && !focus) {
      const esc = window.CSS && CSS.escape ? CSS.escape(caseId) : caseId.replace(/"/g, '\\"');
      const row = document.querySelector(`[data-case-id="${esc}"]`);
      if (row) row.focus({ preventScroll: true });
    }
  } catch (_err) {
    detailRoot.innerHTML = `<div class="state-box error">Network error while loading the case.</div>`;
  }
}

function paintList(cases) {
  lastCases = cases;
  const root = document.getElementById("caseList");
  if (!cases.length) {
    root.innerHTML = `<div class="state-box">No open cases yet. Ask an unsupported question in Chat and it will show up here.</div>`;
    return;
  }
  root.innerHTML = cases.map(renderCaseRow).join("");
  root.querySelectorAll(".case-row").forEach((row) => {
    row.addEventListener("click", () => showCase(row.dataset.caseId, { focus: false }));
  });
}

function casesListUrl() {
  const params = new URLSearchParams();
  const status = document.getElementById("filterStatus")?.value || "";
  const destination = document.getElementById("filterDestination")?.value || "";
  const q = document.getElementById("filterQuery")?.value.trim() || "";
  if (status) params.set("status", status);
  if (destination) params.set("destination", destination);
  if (q) params.set("q", q);
  const query = params.toString();
  return query ? `/api/cases?${query}` : "/api/cases";
}

async function loadCases() {
  const deepCase = selectedCaseFromUrl();
  const deepFocus = focusFromUrl();

  // Chat "Open case" lands here: show only that case, skip the inbox list.
  if (deepCase && deepFocus) {
    setFocusMode(true);
    await showCase(deepCase, { scrollRow: false, focus: true });
    return;
  }

  setFocusMode(false);
  renderListState(`<div class="state-box">Loading cases…</div>`);
  try {
    const response = await fetch(casesListUrl());
    const payload = await response.json();
    if (!response.ok) {
      renderListState(
        `<div class="state-box error">${escapeHtml(payload.error || "Unable to load cases.")}</div>`
      );
      return;
    }
    paintList(payload.cases || []);
    const preselect = deepCase || selectedCaseId;
    if (preselect && (payload.cases || []).some((c) => c.case_id === preselect)) {
      await showCase(preselect, { scrollRow: false, focus: false });
    } else if (preselect && !(payload.cases || []).some((c) => c.case_id === preselect)) {
      selectedCaseId = null;
      document.getElementById("detail").innerHTML =
        `<p class="detail-empty">Select a case from the inbox to review it.</p>`;
    }
  } catch (_err) {
    renderListState(`<div class="state-box error">Network error while loading cases.</div>`);
  }
}

document.getElementById("refreshBtn").addEventListener("click", () => {
  if (focusMode && selectedCaseId) {
    showCase(selectedCaseId, { scrollRow: false, focus: true });
    return;
  }
  loadCases();
});

const filterForm = document.getElementById("filterForm");
if (filterForm) {
  filterForm.addEventListener("submit", (event) => {
    event.preventDefault();
    loadCases();
  });
  document.getElementById("clearFilters").addEventListener("click", () => {
    document.getElementById("filterStatus").value = "";
    document.getElementById("filterDestination").value = "";
    document.getElementById("filterQuery").value = "";
    loadCases();
  });
}

loadHealth();
loadCases();

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible" && !focusMode) loadCases();
});
