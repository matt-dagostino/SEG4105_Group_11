let selectedCaseId = null; // The id of the case currently open in the main area (null when showing the list)
let lastCases = []; // The most recent list of cases, kept so the list can be redrawn without asking the server
let firstLoad = true; // True until the first load finishes (used to open a case from a shared link)
const DEEP_CASE = new URLSearchParams(window.location.search).get("case"); // Case id from the page address (?case=...), read once when the script loads

function token() { // Returns the admin token typed in the sidebar
  return document.getElementById("token").value.trim(); // Read the token input and trim spaces
} // End of token

function actor() { // Returns the name used as the actor on admin actions
  return document.getElementById("actor").value.trim() || "admin@smartroute.local"; // Use the Actor field, or a default admin address when it is empty
} // End of actor

function currentFilters() { // Collects the current values of the three filters
  return { // Return an object with the filter values
    status: document.getElementById("filterStatus").value, // Selected status (empty means all)
    destination: document.getElementById("filterDestination").value, // Selected destination (empty means all)
    q: document.getElementById("filterQuery").value.trim(), // Search text with spaces trimmed
  }; // End of the filter object
} // End of currentFilters

function casesUrl(base) { // Builds a cases URL that includes the active filters
  const filters = currentFilters(); // Read the current filters
  const params = new URLSearchParams(); // Create an empty list of URL parameters
  if (filters.status) params.set("status", filters.status); // Add the status filter when one is chosen
  if (filters.destination) params.set("destination", filters.destination); // Add the destination filter when one is chosen
  if (filters.q) params.set("q", filters.q); // Add the search text when something was typed
  const query = params.toString(); // Turn the parameters into a query string
  return query ? `${base}?${query}` : base; // Append ?query to the base URL only when there is a query
} // End of casesUrl

function authHeaders(json = false) { // Builds the HTTP headers for admin requests
  const headers = { "X-Admin-Token": token() }; // Always send the admin token
  if (json) headers["Content-Type"] = "application/json"; // Add the JSON content type when the request has a JSON body
  return headers; // Return the headers
} // End of authHeaders

function showLifecycleMessage(ok, text) { // Shows a success/error message under the status buttons
  const box = document.getElementById("lifecycleResult"); // Find the message box
  box.hidden = false; // Make the box visible
  box.className = ok ? "state-box" : "state-box error"; // Use the error style unless the action succeeded
  box.textContent = text; // Put the message text in the box
} // End of showLifecycleMessage

function showReplyMessage(ok, text) { // Shows a success/error message under the reply form
  const box = document.getElementById("replyResult"); // Find the message box
  box.hidden = false; // Make the box visible
  box.className = ok ? "state-box" : "state-box error"; // Use the error style unless the action succeeded
  box.textContent = text; // Put the message text in the box
} // End of showReplyMessage

function renderThread(history) { // Builds the HTML for the conversation shown in a case
  if (!history || !history.length) { // If there are no messages...
    return `<div class="state-box">No conversation turns were stored for this case.</div>`; // ...return a "no conversation" notice
  } // End of the empty check
  return `<div class="thread">${history // Start a "thread" container and loop over the messages
    .map((turn) => { // Turn each message into an HTML block
      const role = turn.role || "system"; // Use the message role (customer, assistant, admin), defaulting to system
      // Return the HTML for one message (template string; its HTML lines are not commented individually)
      return `
        <article class="msg ${escapeHtml(role)}">
          <div class="msg-top">
            <span class="msg-speaker">${escapeHtml(speakerLabel(role))}</span>
            <span class="msg-time">${escapeHtml(formatWhen(turn.created_at))}</span>
          </div>
          <p class="msg-body">${escapeHtml(turn.body_redacted || "")}</p>
        </article>
      `; // End of one message's HTML
    }) // End of the message loop callback
    .join("")}</div>`; // Join all messages into one string and close the thread container
} // End of renderThread

function renderCaseRow(item) { // Builds the HTML for one row in the inbox list
  const selected = item.case_id === selectedCaseId ? " is-selected" : ""; // Add the "selected" class when this row is the open case
  const dest = destinationLabel(item.destination); // Look up the friendly destination name
  const ago = timeAgo(item.updated_at || item.created_at); // Work out the "5 min ago" text
  const preview = item.question && item.question !== caseTitle(item) ? `<p class="case-preview">${escapeHtml(item.question)}</p>` : ""; // Build a two-line preview of the customer's question when it differs from the title
  // Return the row's HTML (template string; its HTML lines are not commented individually)
  return `
    <button type="button" class="case-row${selected}" data-case-id="${escapeHtml(item.case_id)}" aria-pressed="${selected ? "true" : "false"}">
      <div class="case-row-main">
        <p class="case-subject">${escapeHtml(caseTitle(item))}</p>
        ${preview}
        <p class="case-meta-line">
          <span class="mono">${escapeHtml(item.case_id)}</span>
          ${dest ? `<span class="sep">•</span><span class="tag tag-${escapeHtml(item.destination)}">${escapeHtml(dest)}</span>` : ""}
          ${ago ? `<span class="sep">•</span><span class="case-time" title="${escapeHtml(formatWhen(item.updated_at || item.created_at))}">${escapeHtml(ago)}</span>` : ""}
        </p>
      </div>
      <div class="case-row-side">
        <span class="pill pill-${escapeHtml(item.status || "unknown")}">${escapeHtml(statusLabel(item.status))}</span>
      </div>
    </button>
  `; // End of the row's HTML
} // End of renderCaseRow

function paintList(cases) { // Draws the list of cases into the inbox
  lastCases = cases; // Remember the cases for later redraws
  const countEl = document.getElementById("caseCount"); // Find the case counter next to the Inbox tab
  if (countEl) countEl.textContent = cases.length; // Keep the counter correct even when the list is empty
  const list = document.getElementById("caseList"); // Find the list container
  if (!cases.length) { // If there are no cases...
    list.innerHTML = `<div class="state-box">No cases match these filters.</div>`; // ...show a "no cases match" notice
    return; // Stop here, nothing else to draw
  } // End of the empty check
  const count = document.getElementById("caseCount"); // Find the case counter next to the Inbox tab
  if (count) count.textContent = cases.length; // Show how many cases there are
  list.innerHTML = cases.map(renderCaseRow).join(""); // Turn every case into a row and insert them
  list.querySelectorAll(".case-row").forEach((row) => { // Loop over the rows just inserted
    row.addEventListener("click", () => showCase(row.dataset.caseId)); // Open the clicked case
  }); // End of the row loop
} // End of paintList

async function loadCases({ keepSelection = true } = {}) { // Loads the list of cases from the server and draws it
  if (typeof refreshStats === "function") refreshStats(); // Refresh the summary tiles too
  const list = document.getElementById("caseList"); // Find the list container
  list.innerHTML = `<div class="state-box">Loading cases…</div>`; // Show a loading message while waiting
  let response = await fetch(casesUrl("/api/admin/cases"), { // Ask the admin endpoint for the cases (with filters)
    headers: token() ? { "X-Admin-Token": token() } : {}, // Send the token when one is entered
  }); // End of the request options
  if (!response.ok) { // If the admin request was refused...
    response = await fetch(casesUrl("/api/cases")); // ...fall back to the public cases endpoint
  } // End of the fallback
  const payload = await response.json(); // Read the JSON reply
  if (!response.ok) { // If that also failed...
    list.innerHTML = `<div class="state-box error">${escapeHtml(payload.error || "unauthorized")}</div>`; // ...show the error message
    return; // Stop here
  } // End of the error check
  paintList(payload.cases || []); // Draw the list
  if (firstLoad) { // The first time only...
    firstLoad = false; // ...mark the first load as done
    const deep = DEEP_CASE; // Read the case id taken from the page address
    if (deep && !selectedCaseId) { // If a shared link named a case and none is open yet...
      await showCase(deep); // ...open that case
      return; // ...and stop
    } // End of the shared-link check
  } // End of the first-load block
  if (keepSelection && selectedCaseId) { // When asked to keep the open case selected...
    const stillThere = (payload.cases || []).some((item) => item.case_id === selectedCaseId); // Check that the open case is still in the filtered list
    if (stillThere) await showCase(selectedCaseId, { reloadList: false }); // If so, reload its details without redrawing the list
    else clearSelection(); // Otherwise close the case and show the list
  } // End of the keep-selection block
} // End of loadCases

function setContext(caseId) { // Switches the main area between the list and one case, and updates the breadcrumb and address bar
  document.getElementById("listView").hidden = Boolean(caseId); // Hide the list when a case is open
  document.getElementById("caseView").hidden = !caseId; // Show the case area only when a case is open
  window.history.replaceState({}, "", caseId ? "/cases?case=" + encodeURIComponent(caseId) : "/cases"); // Update the browser address to match (no page reload)
  if (caseId) window.scrollTo({ top: 0, behavior: "smooth" }); // Scroll to the top when a case opens
  document.querySelectorAll("[data-target]").forEach((el) => { // Find every heading label that names the current case
    el.textContent = caseId ? "· " + caseId : "· no case selected"; // Write the case id there, or "no case selected"
  }); // End of the label loop
  const crumbs = document.getElementById("crumbs"); // Find the breadcrumb bar
  crumbs.innerHTML = // Rebuild the breadcrumb
    `<a href="/ui">Home</a><span class="crumb-sep" aria-hidden="true">›</span>` + // "Home ›" link at the start
    (caseId // If a case is open...
      ? `<a href="/cases" id="crumbAdmin">Cases</a><span class="crumb-sep" aria-hidden="true">›</span><span aria-current="page" class="crumb-current">Case ${escapeHtml(caseId)}</span>` // ...add a "Cases ›" link and the current case name
      : `<span aria-current="page" class="crumb-current">Cases</span>`); // ...otherwise just show "Cases" as the current page
  const link = document.getElementById("crumbAdmin"); // Find the "Cases" breadcrumb link, if it exists
  if (link) link.addEventListener("click", (event) => { event.preventDefault(); clearSelection(); }); // Make that link close the case instead of reloading the page
} // End of setContext

function clearSelection() { // Closes the open case and returns to the list
  selectedCaseId = null; // Forget the selected case
  setContext(null); // Update the view, breadcrumb and address
  document.getElementById("overrideCase").value = ""; // Clear the hidden case id used by the override form
  document.getElementById("lifecycleActions").hidden = true; // Hide the status buttons
  document.getElementById("lifecycleResult").hidden = true; // Hide the status message
  document.getElementById("replyForm").hidden = true; // Hide the reply form
  document.getElementById("replyResult").hidden = true; // Hide the reply message
  document.getElementById("replyMessage").value = ""; // Empty the reply text box
  document.getElementById("detail").innerHTML = // Show the placeholder text in the detail area
    `<p class="detail-empty">Select a case to reply, update its status, delete it, or override the destination.</p>`; // Placeholder text shown when no case is selected
  paintList(lastCases); // Redraw the list so no row looks selected
} // End of clearSelection

async function showCase(caseId, { reloadList = true } = {}) { // Opens one case and loads its details
  selectedCaseId = caseId; // Remember which case is open
  setContext(caseId); // Show the case view and update the breadcrumb
  document.getElementById("overrideCase").value = caseId; // Tell the override form which case it applies to
  document.getElementById("lifecycleActions").hidden = false; // Show the status buttons
  document.getElementById("lifecycleResult").hidden = true; // Hide any old status message
  document.getElementById("replyForm").hidden = false; // Show the reply form
  document.getElementById("replyResult").hidden = true; // Hide any old reply message
  if (reloadList) paintList(lastCases); // Redraw the list so the right row is highlighted

  const detail = document.getElementById("detail"); // Find the detail area
  detail.innerHTML = `<div class="state-box">Loading case…</div>`; // Show a loading message

  let response = await fetch(`/api/cases/${encodeURIComponent(caseId)}`); // Ask the public endpoint for the case
  if (!response.ok && token()) { // If that failed and a token is entered...
    response = await fetch(`/api/admin/cases/${encodeURIComponent(caseId)}`, { // ...ask the admin endpoint instead
      headers: { "X-Admin-Token": token() }, // Send the token
    }); // End of the request options
  } // End of the fallback
  const payload = await response.json(); // Read the JSON reply
  if (!response.ok) { // If the case could not be loaded...
    detail.innerHTML = `<div class="state-box error">${escapeHtml(payload.error || "Unable to load case")}</div>`; // ...show the error message
    return; // Stop here
  } // End of the error check

  const owner = payload.owner || ownerLabel(payload.destination); // Work out the owner's name
  const intent = payload.intent || "—"; // Work out the intent text
  const receipt = payload.receipt; // Get the latest receipt, if any
  const overrideHistory = (payload.overrides || []) // Build the override history list
    .map((item) => { // Loop over each override
      const from = ownerLabel(item.previous_owner || item.previous_destination) || "none"; // Who owned the case before the override
      const to = ownerLabel(item.new_owner || item.new_destination) || "—"; // Who owns it after the override
      return `<li><span class="mono">${escapeHtml(formatWhen(item.created_at))}</span> — ${escapeHtml(from)} → ${escapeHtml(to)} (${escapeHtml(item.actor || "admin")}): ${escapeHtml(item.reason || "")}</li>`; // One list item: when, from, to, who and why
    }) // End of the loop callback
    .join(""); // Join the items into one string

  // Write the whole case into the detail area (template string; its HTML lines are not commented individually)
  detail.innerHTML = `
    <div class="detail-actions">
      <button type="button" class="btn btn-ghost btn-sm" id="backToList">← All cases</button>
    </div>
    <header class="detail-header">
      <h3 class="detail-subject">${escapeHtml(payload.subject || subjectFromCase(payload))}</h3>
      <div class="detail-id-row">
        <span class="mono">${escapeHtml(payload.case_id)}</span>
        ${payload.status ? `<span class="pill pill-${escapeHtml(payload.status)}">${escapeHtml(statusLabel(payload.status))}</span>` : ""}
        <span>Created ${escapeHtml(formatWhen(payload.created_at))}</span>
      </div>
    </header>
    <p class="section-label">Classification</p>
    <dl class="meta-grid meta-tight">
      <div class="meta-item"><dt>Intent</dt><dd>${escapeHtml(intent)}</dd></div>
      ${owner ? `<div class="meta-item"><dt>Owner</dt><dd>${escapeHtml(owner)}</dd></div>` : ""}
      ${destinationLabel(payload.destination) ? `<div class="meta-item"><dt>Queue</dt><dd>${escapeHtml(destinationLabel(payload.destination))}</dd></div>` : ""}
    </dl>
    <p class="section-label">Customer question</p>
    <p class="question-block">${escapeHtml(payload.question || "No question stored.")}</p>
    <div class="routing-callout">
      <strong>Why it was routed</strong>
      ${escapeHtml(explainRouting(payload))}
    </div>
    ${ // Insert the receipt block only when a receipt exists
      receipt // Condition: a receipt exists
        // Receipt block HTML (template string)
        ? `<p class="section-label">Latest receipt</p>
           <p class="question-block">${escapeHtml(receipt.status || "—")} · ${escapeHtml(receipt.remote_id || "no remote id")} · attempt ${escapeHtml(String(receipt.attempt || 1))}${receipt.handoff_ms != null ? ` · ${escapeHtml(String(receipt.handoff_ms))} ms` : ""}</p>` // Receipt line: status, remote id, attempt number and handoff time
        : "" // Otherwise insert nothing
    // End of the receipt block
    }
    ${ // Insert the override history only when there is some
      overrideHistory // Condition: there is override history
        ? `<p class="section-label">Override history</p><ul class="question-block">${overrideHistory}</ul>` // Override history block HTML (template string)
        : "" // Otherwise insert nothing
    // End of the history block
    }
    <p class="section-label">Conversation</p>
    ${renderThread(payload.history)}
    ${renderQualification(payload)}
    <details class="tech-details">
      <summary>Technical details</summary>
      <pre>${escapeHtml(JSON.stringify(payload, null, 2))}</pre>
    </details>
  `; // End of the case HTML
  document.getElementById("backToList").addEventListener("click", clearSelection); // Make the "← All cases" button close the case
} // End of showCase

async function sendReply(event) { // Sends an admin reply to the open case
  event.preventDefault(); // Stop the form from reloading the page
  const result = document.getElementById("replyResult"); // Find the reply message box
  const message = document.getElementById("replyMessage").value.trim(); // Read and trim the reply text
  if (!selectedCaseId) { // If no case is open...
    showReplyMessage(false, "Select a case first."); // ...show an error
    return; // ...and stop
  } // End of the check
  if (!token()) { // If no admin token is entered...
    showReplyMessage(false, "Enter an admin token to send a reply."); // ...show an error
    return; // ...and stop
  } // End of the check
  if (!message) { // If the reply is empty...
    showReplyMessage(false, "Write a reply message first."); // ...show an error
    return; // ...and stop
  } // End of the check

  const response = await fetch( // Send the reply to the server
    `/api/admin/cases/${encodeURIComponent(selectedCaseId)}/reply`, // Address of this case's reply endpoint
    { // Request options
      method: "POST", // Use the POST method
      headers: authHeaders(true), // Send the token and JSON headers
      body: JSON.stringify({ message, actor: actor() }), // Send the message and the actor name
    } // End of the options
  ); // End of the request
  const payload = await response.json(); // Read the JSON reply
  if (!response.ok) { // If the server refused...
    showReplyMessage(false, payload.error || "Reply failed"); // ...show its error message
    return; // ...and stop
  } // End of the error check
  document.getElementById("replyMessage").value = ""; // Clear the reply box
  showReplyMessage(true, "Reply sent."); // Tell the admin the reply was sent
  await loadCases({ keepSelection: true }); // Reload the list and the case so the new reply appears
  result.hidden = false; // Make sure the message box is visible
} // End of sendReply

async function setStatus(status) { // Changes the open case's status (resolved or completed)
  if (!selectedCaseId) { // If no case is open...
    showLifecycleMessage(false, "Select a case first."); // ...show an error
    return; // ...and stop
  } // End of the check
  if (!token()) { // If no admin token is entered...
    showLifecycleMessage(false, "Enter an admin token to change case status."); // ...show an error
    return; // ...and stop
  } // End of the check
  const response = await fetch( // Send the new status to the server
    `/api/admin/cases/${encodeURIComponent(selectedCaseId)}/status`, // Address of this case's status endpoint
    { // Request options
      method: "POST", // Use the POST method
      headers: authHeaders(true), // Send the token and JSON headers
      body: JSON.stringify({ status, actor: actor() }), // Send the status and the actor name
    } // End of the options
  ); // End of the request
  const payload = await response.json(); // Read the JSON reply
  if (!response.ok) { // If the server refused...
    showLifecycleMessage(false, payload.error || `Failed to mark ${status}`); // ...show its error message
    return; // ...and stop
  } // End of the error check
  showLifecycleMessage(true, `Case marked ${status}.`); // Tell the admin the status was changed
  await loadCases({ keepSelection: true }); // Reload the list and the case
} // End of setStatus

async function deleteSelectedCase() { // Deletes the open case after asking for confirmation
  if (!selectedCaseId) { // If no case is open...
    showLifecycleMessage(false, "Select a case first."); // ...show an error
    return; // ...and stop
  } // End of the check
  if (!token()) { // If no admin token is entered...
    showLifecycleMessage(false, "Enter an admin token to delete a case."); // ...show an error
    return; // ...and stop
  } // End of the check
  const caseId = selectedCaseId; // Remember the id (the selection is cleared later)
  const confirmed = window.confirm( // Ask the admin to confirm the deletion
    `Permanently delete ${caseId}? This cannot be undone.` // Confirmation message
  ); // End of confirm
  if (!confirmed) return; // If they cancel, do nothing

  const response = await fetch(`/api/admin/cases/${encodeURIComponent(caseId)}`, { // Send the delete request
    method: "DELETE", // Use the DELETE method
    headers: authHeaders(), // Send the token
  }); // End of the request
  const payload = await response.json(); // Read the JSON reply
  if (!response.ok) { // If the server refused...
    showLifecycleMessage(false, payload.error || "Delete failed"); // ...show its error message
    return; // ...and stop
  } // End of the error check
  selectedCaseId = null; // Forget the selected case
  setContext(null); // Return to the list view
  document.getElementById("overrideCase").value = ""; // Clear the override form's case id
  document.getElementById("lifecycleActions").hidden = true; // Hide the status buttons
  document.getElementById("replyForm").hidden = true; // Hide the reply form
  document.getElementById("detail").innerHTML = // Show a "deleted" note in the detail area
    `<p class="detail-empty">Deleted ${escapeHtml(caseId)}. Select another case, or adjust filters.</p>`; // Text of that note
  showLifecycleMessage(true, `Deleted ${caseId}.`); // Show a success message
  await loadCases({ keepSelection: false }); // Reload the list without any selection
} // End of deleteSelectedCase

document.getElementById("refreshBtn").addEventListener("click", () => loadCases()); // Make the Refresh button reload the list
function applyFilters() { // Applies the current filters and returns to the list
  if (selectedCaseId) { // If a case is open...
    selectedCaseId = null; // ...forget it
    setContext(null); // ...and show the list
  } // End of the check
  loadCases({ keepSelection: false }); // Reload the list with the new filters
} // End of applyFilters
let filterTimer; // Timer used to wait until the visitor stops typing
document.getElementById("filterQuery").addEventListener("input", () => { // When the visitor types in the search box...
  clearTimeout(filterTimer); // ...cancel the previous timer
  filterTimer = setTimeout(applyFilters, 300); // ...and apply the filters 300 ms after the last keystroke
}); // End of the typing handler
document.getElementById("filterForm").addEventListener("submit", (event) => { // When the filter form is submitted...
  event.preventDefault(); // ...stop the page reloading
  applyFilters(); // ...apply the filters
}); // End of the submit handler
document.getElementById("clearFilters").addEventListener("click", () => { // When "Clear filters" is clicked...
  document.getElementById("filterStatus").value = ""; // ...reset the status dropdown
  document.getElementById("filterDestination").value = ""; // ...reset the destination dropdown
  document.getElementById("filterQuery").value = ""; // ...empty the search box
  applyFilters(); // ...and apply the cleared filters
}); // End of the clear handler
document.getElementById("replyForm").addEventListener("submit", sendReply); // Send a reply when the reply form is submitted
document.getElementById("cancelReply").addEventListener("click", () => { // When the reply Cancel button is clicked...
  document.getElementById("replyMessage").value = ""; // ...empty the reply text
  document.getElementById("replyResult").hidden = true; // ...and hide the reply message
}); // End of the reply cancel handler
document.getElementById("cancelOverride").addEventListener("click", () => { // When the override Cancel button is clicked...
  document.getElementById("reason").value = ""; // ...empty the reason field
  document.getElementById("overrideResult").hidden = true; // ...and hide the override message
}); // End of the override cancel handler
document.getElementById("tokenToggle").addEventListener("click", (event) => { // When the eye button is clicked...
  const input = document.getElementById("token"); // Find the token input
  const show = input.type === "password"; // Check whether the token is currently hidden
  input.type = show ? "text" : "password"; // Switch between hidden (password) and visible (text)
  const btn = event.currentTarget; // Get the button that was clicked
  btn.setAttribute("aria-pressed", String(show)); // Tell screen readers whether the token is shown
  btn.setAttribute("aria-label", show ? "Hide token" : "Show token"); // Update the accessible label
  btn.title = show ? "Hide token" : "Show token"; // Update the tooltip
  btn.classList.toggle("is-on", show); // Highlight the button while the token is visible
}); // End of the toggle handler
document.getElementById("resolveBtn").addEventListener("click", () => setStatus("resolved")); // "Mark resolved" sets the status to resolved
document.getElementById("completeBtn").addEventListener("click", () => setStatus("completed")); // "Mark completed" sets the status to completed
document.getElementById("deleteBtn").addEventListener("click", deleteSelectedCase); // "Delete case" deletes the open case

document.getElementById("overrideForm").addEventListener("submit", async (event) => { // When the override form is submitted...
  event.preventDefault(); // Stop the page reloading
  const caseId = document.getElementById("overrideCase").value; // Read which case the override applies to
  const result = document.getElementById("overrideResult"); // Find the override message box
  if (!caseId) { // If no case is selected...
    result.hidden = false; // ...show the message box
    result.className = "state-box error"; // ...with the error style
    result.textContent = "Select a case first."; // ...and an error text
    return; // ...then stop
  } // End of the check
  if (!token()) { // If no admin token is entered...
    result.hidden = false; // ...show the message box
    result.className = "state-box error"; // ...with the error style
    result.textContent = "Enter an admin token to apply an override."; // ...and an error text
    return; // ...then stop
  } // End of the check
  const response = await fetch(`/api/admin/cases/${encodeURIComponent(caseId)}/override`, { // Send the override to the server
    method: "POST", // Use the POST method
    headers: authHeaders(true), // Send the token and JSON headers
    body: JSON.stringify({ // Body of the request
      new_destination: document.getElementById("newDestination").value, // The destination chosen in the dropdown
      reason: document.getElementById("reason").value, // The reason typed by the admin
      actor: actor(), // The actor name
    }), // End of the body
  }); // End of the request
  const payload = await response.json(); // Read the JSON reply
  result.hidden = false; // Show the message box
  result.className = response.ok ? "state-box" : "state-box error"; // Use the normal style on success, the error style otherwise
  result.textContent = response.ok // Write the result text
    ? `Override applied: ${payload.previous_owner || payload.previous_destination || "none"} → ${payload.new_owner || payload.new_destination}` // Success text showing the previous and new owner
    : payload.error || `Override failed (${response.status})`; // Error text from the server
  if (response.ok) { // If it worked...
    await loadCases({ keepSelection: true }); // ...reload the list and the case
  } // End of the success check
}); // End of the override handler

const REPORT_COLORS = ["#2E4B3C", "#FFA74F", "#D4430F", "#09332C", "#C9A66B"]; // Colours used for the report's bars and donuts
const REPORT_LABELS = { // Display names for the keys in the report
  review: "Review", sales: "Sales", support: "Support", // Intent names
  crm: "CRM", helpdesk: "Support", review_queue: "Review queue", none: "Not routed", // Destination names
  qualifying: "Qualifying", routed: "Routed", open: "Open", // Status names
  acknowledged: "Acknowledged", other: "Other", // Receipt names
}; // End of the names table
const REPORT_DEST_COLORS = { crm: "#D4430F", helpdesk: "#2E4B3C", review_queue: "#FFA74F", none: "#C9A66B" }; // Fixed colours for each destination in the report bars

function reportLabel(key, group) { // Returns the display name for a report key
  if (group === "status" && key === "none") return "No status yet"; // The status "none" is shown as "No status yet"
  return REPORT_LABELS[key] || key; // Otherwise use the table, or the raw key
} // End of reportLabel

function reportBars(title, data, group) { // Builds a block of horizontal bars (intents or destinations)
  const entries = Object.entries(data || {}); // Turn the data object into a list of [key, value] pairs
  const total = entries.reduce((n, [, v]) => n + v, 0) || 1; // Add up all the values (at least 1 so we never divide by zero)
  const rows = entries // Build one row per entry
    .sort((a, b) => b[1] - a[1]) // Sort from the largest to the smallest
    .map(([key, value], i) => { // Turn each entry into an HTML row
      const pct = Math.round((value / total) * 100); // The bar's width as a percentage of the total
      const color = group === "destination" ? REPORT_DEST_COLORS[key] || REPORT_COLORS[i % 5] : REPORT_COLORS[i % 5]; // Pick a fixed destination colour, or a palette colour by position
      // Return the row's HTML (template string; its HTML lines are not commented individually)
      return `<li class="bar-row">
        <span class="bar-label">${escapeHtml(reportLabel(key, group))}</span>
        <span class="bar-track" role="img" aria-label="${escapeHtml(reportLabel(key, group))}: ${value} of ${total}"><span class="bar-fill" style="width:${pct}%;background:${color}"></span></span>
        <span class="bar-value">${value}</span>
      </li>`; // End of one row's HTML
    }) // End of the row callback
    .join(""); // Join the rows into one string
  return `<section class="rep-block"><h4>${escapeHtml(title)}</h4><ul class="bars">${rows || '<li class="rep-empty">No data yet</li>'}</ul></section>`; // Return the whole block, or "No data yet" when empty
} // End of reportBars

function reportDonut(title, data, group) { // Builds a donut chart with a legend (statuses or receipts)
  const entries = Object.entries(data || {}); // Turn the data object into a list of [key, value] pairs
  const total = entries.reduce((n, [, v]) => n + v, 0); // Add up all the values
  let acc = 0; // Running total used to place each segment
  const stops = entries.map(([, v], i) => { // Build one gradient stop per entry
    const from = (acc / (total || 1)) * 100; // Where this segment starts, as a percentage
    acc += v; // Move the running total forward
    const to = (acc / (total || 1)) * 100; // Where this segment ends, as a percentage
    return `${REPORT_COLORS[i % 5]} ${from}% ${to}%`; // Return the colour with its start and end
  }); // End of the stops list
  const bg = total ? `conic-gradient(${stops.join(",")})` : "var(--surface-3)"; // Build the donut's gradient (grey ring when there is no data)
  const legend = entries // Build the legend rows
    .map(([key, v], i) => `<li><span class="dot" style="background:${REPORT_COLORS[i % 5]}"></span><span>${escapeHtml(reportLabel(key, group))}</span><strong>${v}</strong></li>`) // Each row has a coloured dot, the label and the count
    .join(""); // Join the rows into one string
  // Return the donut and legend (template string; its HTML lines are not commented individually)
  return `<section class="rep-block"><h4>${escapeHtml(title)}</h4>
    <div class="rep-donut-wrap">
      <div class="rep-donut" style="background:${bg}" role="img" aria-label="${escapeHtml(title)}: ${total} total"><span class="rep-donut-hole"><strong>${total}</strong><small>total</small></span></div>
      <ul class="legend">${legend || '<li class="rep-empty">No data yet</li>'}</ul>
    </div></section>`; // End of the donut HTML
} // End of reportDonut

async function loadPerformanceReport() { // Loads the performance report from the server and draws it
  const box = document.getElementById("performanceReport"); // Find the report container
  box.innerHTML = `<div class="state-box">Loading report…</div>`; // Show a loading message
  const response = await fetch("/api/admin/report", { // Ask the server for the report
    headers: token() ? { "X-Admin-Token": token() } : {}, // Send the token when one is entered
  }); // End of the request options
  const payload = await response.json(); // Read the JSON reply
  if (!response.ok) { // If the server refused...
    box.innerHTML = `<div class="state-box error">${escapeHtml(payload.error || "Unable to load report")}</div>`; // ...show the error message
    return; // ...and stop
  } // End of the error check
  const card = (icon, label, value) => // Helper that builds one stat card (icon, number and label)
    `<div class="rep-card"><span class="rep-icon rep-icon-${icon}" aria-hidden="true"></span><strong>${escapeHtml(String(value || 0))}</strong><span>${label}</span></div>`; // HTML for one stat card
  // Write the whole report into the page (template string; its HTML lines are not commented individually)
  box.innerHTML = `
    <div class="rep-cards">
      ${card("inquiries", "Inquiries", payload.inquiries)}
      ${card("faqs", "FAQs", payload.faqs)}
      ${card("overrides", "Overrides", payload.overrides)}
    </div>
    ${reportBars("Intents", payload.by_intent, "intent")}
    ${reportBars("Destinations", payload.by_destination, "destination")}
    <div class="rep-donuts">
      ${reportDonut("Statuses", payload.by_status, "status")}
      ${reportDonut("Receipts", payload.receipts, "receipts")}
    </div>
    <p class="case-time">Generated ${escapeHtml(timeAgo(payload.generated_at) || formatWhen(payload.generated_at))}</p>
  `; // End of the report HTML
  animateCounts(box); // Count the big numbers up from zero
} // End of loadPerformanceReport

function selectTab(name) { // Switches between the Inbox and Performance tabs
  const perf = name === "perf"; // True when the Performance tab was chosen
  document.getElementById("paneInbox").hidden = perf; // Hide the inbox when showing performance
  document.getElementById("panePerf").hidden = !perf; // Show the performance report only on its tab
  [["tabInbox", !perf], ["tabPerf", perf]].forEach(([id, on]) => { // Update both tab buttons
    const t = document.getElementById(id); // Find the tab button
    t.classList.toggle("is-active", on); // Mark it active or not
    t.setAttribute("aria-selected", String(on)); // Tell screen readers which tab is selected
  }); // End of the tab loop
  if (perf) loadPerformanceReport(); // Load fresh report data when opening the Performance tab
} // End of selectTab
document.getElementById("tabInbox").addEventListener("click", () => selectTab("inbox")); // Clicking "Inbox" shows the inbox tab
document.getElementById("tabPerf").addEventListener("click", () => selectTab("perf")); // Clicking "Performance" shows the performance tab

document.getElementById("reportBtn").addEventListener("click", loadPerformanceReport); // "Refresh report" reloads the report

loadHealth(); // Show the AI provider name in the badge
setContext(null); // Start on the list view with the breadcrumb
loadCases({ keepSelection: false }); // Load the list of cases
loadPerformanceReport(); // Load the performance report in the background
