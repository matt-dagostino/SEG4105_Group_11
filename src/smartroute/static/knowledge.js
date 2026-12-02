let faqs = [];
let selectedFaqId = null;

function token() {
  return document.getElementById("token").value.trim();
}

function authHeaders(json = false) {
  const headers = { "X-Admin-Token": token() };
  if (json) headers["Content-Type"] = "application/json";
  return headers;
}

function linesToList(value) {
  return String(value || "")
    .split(/\n+/)
    .map((line) => line.trim())
    .filter(Boolean);
}

function listToLines(values) {
  return (values || []).join("\n");
}

function showResult(ok, text) {
  const box = document.getElementById("faqResult");
  box.hidden = false;
  box.className = ok ? "state-box" : "state-box error";
  box.textContent = text;
}

function renderFaqRow(item) {
  const selected = item.faq_id === selectedFaqId ? " is-selected" : "";
  const preview = (item.answer || "").trim();
  const short = preview.length > 110 ? `${preview.slice(0, 107).trim()}…` : preview;
  return `
    <button type="button" class="faq-row${selected}" data-faq-id="${escapeHtml(item.faq_id)}">
      <div class="faq-row-main">
        <p class="faq-title">${escapeHtml(item.title || item.faq_id)}</p>
        <p class="faq-meta-line">
          <span class="mono">${escapeHtml(item.faq_id)}</span>
          <span>${escapeHtml(item.phrase || "")}</span>
        </p>
        <p class="faq-preview">${escapeHtml(short || "No answer")}</p>
      </div>
    </button>
  `;
}

function paintList() {
  const root = document.getElementById("faqList");
  const query = (document.getElementById("faqSearch").value || "").trim().toLowerCase();
  const filtered = !query
    ? faqs
    : faqs.filter((item) => {
        const blob = [
          item.faq_id,
          item.title,
          item.phrase,
          item.answer,
          ...(item.paraphrases || []),
        ]
          .join(" ")
          .toLowerCase();
        return blob.includes(query);
      });

  if (!filtered.length) {
    root.innerHTML = `<div class="state-box">No FAQ entries match.</div>`;
    return;
  }
  root.innerHTML = filtered.map(renderFaqRow).join("");
  root.querySelectorAll(".faq-row").forEach((row) => {
    row.addEventListener("click", () => editFaq(row.dataset.faqId));
  });
}

function resetForm() {
  selectedFaqId = null;
  document.getElementById("editingId").value = "";
  document.getElementById("faqId").value = "";
  document.getElementById("faqId").disabled = false;
  document.getElementById("faqTitle").value = "";
  document.getElementById("faqPhrase").value = "";
  document.getElementById("faqParaphrases").value = "";
  document.getElementById("faqExclude").value = "";
  document.getElementById("faqAnswer").value = "";
  document.getElementById("formHeading").textContent = "Add FAQ entry";
  document.getElementById("saveFaqBtn").textContent = "Save to knowledge base";
  document.getElementById("deleteFaqBtn").hidden = true;
  document.getElementById("faqResult").hidden = true;
  paintList();
}

function editFaq(faqId) {
  const item = faqs.find((faq) => faq.faq_id === faqId);
  if (!item) return;
  selectedFaqId = faqId;
  document.getElementById("editingId").value = item.faq_id;
  document.getElementById("faqId").value = item.faq_id;
  document.getElementById("faqId").disabled = true;
  document.getElementById("faqTitle").value = item.title || "";
  document.getElementById("faqPhrase").value = item.phrase || "";
  document.getElementById("faqParaphrases").value = listToLines(item.paraphrases);
  document.getElementById("faqExclude").value = listToLines(item.exclude);
  document.getElementById("faqAnswer").value = item.answer || "";
  document.getElementById("formHeading").textContent = "Edit FAQ entry";
  document.getElementById("saveFaqBtn").textContent = "Update knowledge base";
  document.getElementById("deleteFaqBtn").hidden = false;
  document.getElementById("faqResult").hidden = true;
  paintList();
}

async function loadFaqs() {
  const root = document.getElementById("faqList");
  root.innerHTML = `<div class="state-box">Loading knowledge base…</div>`;
  try {
    const response = await fetch("/api/admin/faqs", {
      headers: token() ? { "X-Admin-Token": token() } : {},
    });
    const payload = await response.json();
    if (!response.ok) {
      root.innerHTML = `<div class="state-box error">${escapeHtml(payload.error || "Unable to load FAQs")}</div>`;
      return;
    }
    faqs = payload.faqs || [];
    paintList();
  } catch (_err) {
    root.innerHTML = `<div class="state-box error">Network error while loading FAQs.</div>`;
  }
}

document.getElementById("refreshBtn").addEventListener("click", loadFaqs);
document.getElementById("newFaqBtn").addEventListener("click", resetForm);
document.getElementById("faqSearch").addEventListener("input", paintList);

document.getElementById("faqForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!token()) {
    showResult(false, "Enter an admin token to save knowledge.");
    return;
  }
  const editingId = document.getElementById("editingId").value.trim();
  const body = {
    faq_id: editingId || document.getElementById("faqId").value.trim() || null,
    title: document.getElementById("faqTitle").value.trim(),
    phrase: document.getElementById("faqPhrase").value.trim(),
    answer: document.getElementById("faqAnswer").value.trim(),
    paraphrases: linesToList(document.getElementById("faqParaphrases").value),
    exclude: linesToList(document.getElementById("faqExclude").value),
  };
  const response = await fetch("/api/admin/faqs", {
    method: "POST",
    headers: authHeaders(true),
    body: JSON.stringify(body),
  });
  const payload = await response.json();
  if (!response.ok) {
    showResult(false, payload.error || "Save failed");
    return;
  }
  showResult(true, `Saved ${payload.faq_id}. Chat will use this answer on matching questions.`);
  await loadFaqs();
  editFaq(payload.faq_id);
});

document.getElementById("deleteFaqBtn").addEventListener("click", async () => {
  const faqId = document.getElementById("editingId").value.trim();
  if (!faqId) return;
  if (!token()) {
    showResult(false, "Enter an admin token to delete knowledge.");
    return;
  }
  if (!window.confirm(`Delete ${faqId} from the knowledge base?`)) return;
  const response = await fetch(`/api/admin/faqs/${encodeURIComponent(faqId)}`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  const payload = await response.json();
  if (!response.ok) {
    showResult(false, payload.error || "Delete failed");
    return;
  }
  resetForm();
  showResult(true, `Deleted ${faqId}.`);
  await loadFaqs();
});

loadHealth();
loadFaqs();
