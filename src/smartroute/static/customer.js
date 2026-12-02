let demoOpenCaseRead = true;
let pending = false;

function threadEl() {
  return document.getElementById("thread");
}

function showError(message) {
  const banner = document.getElementById("errorBanner");
  if (!message) {
    banner.hidden = true;
    banner.textContent = "";
    return;
  }
  banner.hidden = false;
  banner.textContent = message;
}

function scrollThreadToEnd() {
  const thread = threadEl();
  thread.scrollTop = thread.scrollHeight;
}

function appendCustomer(text) {
  const card = document.createElement("article");
  card.className = "bubble-card customer";
  card.innerHTML = `
    <div class="bubble-meta"><span>You</span></div>
    <p class="msg-body">${escapeHtml(text)}</p>
  `;
  threadEl().appendChild(card);
  scrollThreadToEnd();
}

function appendAssistant(payload) {
  const card = document.createElement("article");
  const isFaq = payload.status === "answered" && payload.source;
  const isCase =
    payload.case_id &&
    payload.status !== "answered" &&
    ["routed", "review", "qualifying", "taken_over"].includes(payload.status);

  card.className = `bubble-card assistant${isFaq ? " faq" : ""}${isCase ? " case-confirm" : ""}`;

  let body = escapeHtml(payload.reply || "");
  // Source citation is rendered separately for FAQ answers.
  if (isFaq && payload.source) {
    const marker = `\n\nSource: ${payload.source}`;
    if ((payload.reply || "").endsWith(marker)) {
      body = escapeHtml((payload.reply || "").slice(0, -marker.length));
    }
  }

  let extra = "";
  if (isFaq && payload.source) {
    extra = `<p class="citation">Source: ${escapeHtml(payload.source)}</p>`;
  }
  if (isCase) {
    const openLink = demoOpenCaseRead
      ? `<a class="btn btn-primary btn-sm" href="/cases?case=${encodeURIComponent(payload.case_id)}&focus=1">Open case</a>`
      : "";
    extra = `
      <div class="case-confirm-actions">
        <span class="mono">${escapeHtml(payload.case_id)}</span>
        ${openLink}
        <a class="btn btn-ghost btn-sm" href="/cases">View inbox</a>
      </div>
    `;
  }

  card.innerHTML = `
    <div class="bubble-meta"><span>SmartRoute</span></div>
    <p class="msg-body">${body}</p>
    ${extra}
  `;
  threadEl().appendChild(card);
  scrollThreadToEnd();
}

function setPending(isPending) {
  pending = isPending;
  document.getElementById("sendBtn").disabled = isPending;
  document.getElementById("pendingNote").hidden = !isPending;
  document.querySelectorAll(".starter").forEach((btn) => {
    btn.disabled = isPending;
  });
}

async function sendMessage(rawMessage) {
  showError("");
  const message = (rawMessage || "").trim();
  if (!message || pending) return;

  const draft = {
    case_id: document.getElementById("case_id").value || null,
    message,
    budget: document.getElementById("budget").value
      ? Number(document.getElementById("budget").value)
      : null,
    company_size: document.getElementById("company_size").value
      ? Number(document.getElementById("company_size").value)
      : null,
    urgency: document.getElementById("urgency").value || null,
    contact: document.getElementById("contact").value || null,
  };

  appendCustomer(message);
  document.getElementById("message").value = "";
  setPending(true);

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(draft),
    });
    const payload = await response.json();
    if (!response.ok) {
      showError(payload.error || "Request failed. Your question is still in the conversation above — try again.");
      document.getElementById("message").value = message;
      setPending(false);
      return;
    }
    appendAssistant(payload);
    if (payload.case_id) {
      document.getElementById("case_id").value = payload.case_id;
    } else if (payload.status === "answered") {
      document.getElementById("case_id").value = "";
    }
  } catch (_err) {
    showError("Network error. Your question was kept — check the connection and send again.");
    document.getElementById("message").value = message;
  } finally {
    setPending(false);
    document.getElementById("message").focus();
  }
}

document.getElementById("chatForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  await sendMessage(document.getElementById("message").value);
});

document.getElementById("message").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    document.getElementById("chatForm").requestSubmit();
  }
});

document.querySelectorAll(".starter").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.getElementById("message").value = btn.dataset.q || "";
    document.getElementById("message").focus();
  });
  btn.addEventListener("dblclick", async () => {
    await sendMessage(btn.dataset.q || "");
  });
});

loadHealth().then((health) => {
  if (health && typeof health.demo_open_case_read === "boolean") {
    demoOpenCaseRead = health.demo_open_case_read;
  }
});
