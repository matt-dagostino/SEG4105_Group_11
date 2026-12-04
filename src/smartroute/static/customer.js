let demoOpenCaseRead = true; // Whether the "Open case" link should be shown (the server can switch it off for demos)
let pending = false; // True while a message is being sent, so a second one cannot start

function threadEl() { // Returns the element that holds the conversation
  return document.getElementById("thread"); // Look it up by its id
} // End of threadEl

function showError(message) { // Shows or hides the red error banner above the chat box
  const banner = document.getElementById("errorBanner"); // Find the banner element
  if (!message) { // If there is no message to show...
    banner.hidden = true; // ...hide the banner
    banner.textContent = ""; // ...and clear its text
    return; // ...then stop
  } // End of the check
  banner.hidden = false; // Otherwise make the banner visible
  banner.textContent = message; // ...and fill it with the message
} // End of showError

function scrollThreadToEnd() { // Scrolls the conversation to the newest message
  const thread = threadEl(); // Get the conversation element
  thread.scrollTop = thread.scrollHeight; // Move the scroll position to the bottom
} // End of scrollThreadToEnd

function appendCustomer(text) { // Adds the customer's message bubble to the conversation
  const card = document.createElement("article"); // Create an empty <article> element
  card.className = "bubble-card customer"; // Give it the customer bubble styling
  // Fill it with the sender label and the (escaped) message text (template string)
  card.innerHTML = `
    <div class="bubble-meta"><span>You</span></div>
    <p class="msg-body">${escapeHtml(text)}</p>
  `; // End of the bubble HTML
  threadEl().appendChild(card); // Add the bubble to the conversation
  scrollThreadToEnd(); // Scroll down so it is visible
} // End of appendCustomer

function appendAssistant(payload) { // Adds SmartRoute's reply bubble to the conversation
  const card = document.createElement("article"); // Create an empty <article> element
  const isFaq = payload.status === "answered" && payload.source; // True when this reply is an approved FAQ answer with a source
  const isCase = // True when the reply opened or updated a support/sales case (multi-line condition begins)
    payload.case_id && // ...a case id exists, and
    payload.status !== "answered" && // ...it was not simply answered, and
    ["routed", "review", "qualifying", "taken_over"].includes(payload.status); // ...the status is one of the case statuses

  card.className = `bubble-card assistant${isFaq ? " faq" : ""}${isCase ? " case-confirm" : ""}`; // Set the bubble styling, adding "faq" or "case-confirm" when they apply

  let body = escapeHtml(payload.reply || ""); // Start with the reply text made safe for HTML
  // Source citation is rendered separately for FAQ answers.
  if (isFaq && payload.source) { // For FAQ answers with a source...
    const marker = `\n\nSource: ${payload.source}`; // ...build the "Source: ..." text that the server appends to the reply
    if ((payload.reply || "").endsWith(marker)) { // ...if the reply ends with that text...
      body = escapeHtml((payload.reply || "").slice(0, -marker.length)); // ...remove it from the body so it is not shown twice
    } // End of the ends-with check
  } // End of the FAQ check

  let extra = ""; // Extra HTML shown under the reply (empty by default)
  if (isFaq && payload.source) { // For FAQ answers with a source...
    extra = `<p class="citation">Source: ${escapeHtml(payload.source)}</p>`; // ...show the source as a citation line
  } // End of the FAQ check
  if (isCase) { // For case replies...
    const openLink = demoOpenCaseRead // Build the "Open case" button only when the server allows it
      ? `<a class="btn btn-primary btn-sm" href="/cases?case=${encodeURIComponent(payload.case_id)}&focus=1">Open case</a>` // The button links to the case on the Cases page
      : ""; // Otherwise there is no button
    // Show the case id and the buttons (template string)
    extra = `
      <div class="case-confirm-actions">
        <span class="mono">${escapeHtml(payload.case_id)}</span>
        ${openLink}
        <a class="btn btn-ghost btn-sm" href="/cases">View inbox</a>
      </div>
    `; // End of the buttons HTML
  } // End of the case check

  // Fill the bubble with the sender label, the reply text and the extras (template string)
  card.innerHTML = `
    <div class="bubble-meta"><span>SmartRoute</span></div>
    <p class="msg-body">${body}</p>
    ${extra}
  `; // End of the bubble HTML
  threadEl().appendChild(card); // Add the bubble to the conversation
  scrollThreadToEnd(); // Scroll down so it is visible
} // End of appendAssistant

function showTyping(on) { // Shows or hides the animated "typing" dots
  document.body.classList.toggle("is-thinking", on); // Tell the page it is thinking (the logo wheels spin) while "on" is true
  const existing = document.getElementById("typing"); // Look for an existing typing indicator
  if (!on) { if (existing) existing.remove(); return; } // When turning it off, remove the indicator and stop
  if (existing) return; // If it is already showing, do nothing
  const el = document.createElement("div"); // Create the indicator element
  el.id = "typing"; // Give it an id so it can be found later
  el.className = "typing"; // Give it the typing style
  el.setAttribute("aria-label", "SmartRoute is typing"); // Add an accessible label for screen readers
  el.innerHTML = "<span></span><span></span><span></span>"; // Add the three animated dots
  threadEl().appendChild(el); // Add it to the conversation
  scrollThreadToEnd(); // Scroll down so it is visible
} // End of showTyping

function autosize() { // Makes the message box grow with its text (up to 160px)
  const el = document.getElementById("message"); // Find the message box
  el.style.height = "auto"; // Reset its height so it can shrink
  el.style.height = Math.min(el.scrollHeight, 160) + "px"; // Set the height to fit the text, but no taller than 160px
} // End of autosize

function setPending(isPending) { // Disables or enables the controls while a message is being sent
  pending = isPending; // Remember whether a message is being sent
  document.getElementById("sendBtn").disabled = isPending; // Disable the send button while sending
  document.getElementById("pendingNote").hidden = !isPending; // Show the "Sending…" note while sending
  document.querySelectorAll("[data-q]").forEach((btn) => { // Loop over every suggested-question button
    btn.disabled = isPending; // Disable it while sending
  }); // End of the button loop
} // End of setPending

async function sendMessage(rawMessage) { // Sends a message to the server and shows the reply
  showError(""); // Clear any old error
  const message = (rawMessage || "").trim(); // Get the message text without spaces around it
  if (!message || pending) return; // Do nothing for empty messages or while another is sending

  const draft = { // Build the data sent to the server
    case_id: document.getElementById("case_id").value || null, // The current case id, or null for a new conversation
    message, // The message text
    budget: document.getElementById("budget").value // Budget, if the visitor entered one...
      ? Number(document.getElementById("budget").value) // ...converted to a number...
      : null, // ...otherwise null
    company_size: document.getElementById("company_size").value // Company size, if entered...
      ? Number(document.getElementById("company_size").value) // ...converted to a number...
      : null, // ...otherwise null
    urgency: document.getElementById("urgency").value || null, // Urgency text, or null
    contact: document.getElementById("contact").value || null, // Contact email, or null
  }; // End of the data

  appendCustomer(message); // Show the customer's message in the conversation
  document.getElementById("message").value = ""; // Empty the message box
  autosize(); // Shrink the box back to one line
  const starters = document.getElementById("starters"); // Find the suggested-question block
  starters.classList.add("compact"); // Shrink it to a single scrolling strip so it stays visible during the chat
  document.getElementById("composerWrap").prepend(starters); // Move it just above the message box so the questions stay one click away
  const stage = document.getElementById("chatStage"); // Find the chat area
  if (stage.classList.contains("is-empty")) { // If this is the first message...
    stage.classList.remove("is-empty"); // ...switch from the welcome layout to the conversation layout
    stage.appendChild(document.getElementById("composerWrap")); // ...move the message box to the bottom of the chat area
    document.getElementById("message").rows = 1; // ...make the box a single row
    autosize(); // ...and resize it
  } // End of the first-message block
  setPending(true); // Mark the app as busy
  showTyping(true); // Show the typing dots

  try { // Start a try block to catch network problems
    const response = await fetch("/api/chat", { // Send the message to the chat endpoint
      method: "POST", // Use the POST method
      headers: { "Content-Type": "application/json" }, // Say the body is JSON
      body: JSON.stringify(draft), // Send the data as JSON
    }); // End of the request
    const payload = await response.json(); // Read the JSON reply
    if (!response.ok) { // If the server returned an error...
      showError(payload.error || "Request failed. Your question is still in the conversation above — try again."); // ...show it (or a friendly default)
      document.getElementById("message").value = message; // ...put the message back in the box so it is not lost
      autosize(); // ...resize the box
      showTyping(false); // ...hide the typing dots
      setPending(false); // ...unlock the controls
      return; // ...and stop
    } // End of the error check
    appendAssistant(payload); // Show SmartRoute's reply
    if (payload.case_id) { // If the reply belongs to a case...
      document.getElementById("case_id").value = payload.case_id; // ...remember the case id so later messages continue the same case
    } else if (payload.status === "answered") { // Otherwise, if it was a plain FAQ answer...
      document.getElementById("case_id").value = ""; // ...forget any case id so the next question starts fresh
    } // End of the case check
  } catch (_err) { // If the network request failed...
    showError("Network error. Your question was kept — check the connection and send again."); // ...show a network error message
    document.getElementById("message").value = message; // ...put the message back in the box
  } finally { // Whatever happened, finally...
    showTyping(false); // ...hide the typing dots
    setPending(false); // ...unlock the controls
    document.getElementById("message").focus(); // ...and put the cursor back in the message box
  } // End of the try/catch/finally
} // End of sendMessage

document.getElementById("chatForm").addEventListener("submit", async (event) => { // When the chat form is submitted...
  event.preventDefault(); // ...stop the page reloading
  await sendMessage(document.getElementById("message").value); // ...send what is in the message box
}); // End of the submit handler

document.getElementById("message").addEventListener("input", autosize); // Resize the message box every time the visitor types

document.getElementById("message").addEventListener("keydown", (event) => { // When a key is pressed in the message box...
  if (event.key === "Enter" && !event.shiftKey) { // ...and it is Enter without Shift...
    event.preventDefault(); // ...stop it adding a new line
    document.getElementById("chatForm").requestSubmit(); // ...submit the form instead
  } // End of the Enter check
}); // End of the key handler

document.querySelectorAll("[data-q]").forEach((btn) => { // Loop over every suggested-question button or card
  btn.addEventListener("click", async () => { // When it is clicked...
    await sendMessage(btn.dataset.q || ""); // ...send its built-in question immediately
  }); // End of the click handler
}); // End of the button loop

loadHealth().then((health) => { // Ask the server for its health info, then...
  if (health && typeof health.demo_open_case_read === "boolean") { // ...if it tells us whether the "Open case" link is allowed...
    demoOpenCaseRead = health.demo_open_case_read; // ...remember that setting
  } // End of the check
}); // End of the health handler

(function setGreeting() { // Immediately-run function that sets the time-of-day greeting
  const hour = new Date().getHours(); // Get the current hour (0-23)
  const word = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening"; // Choose Good morning, afternoon or evening
  const el = document.getElementById("greeting"); // Find the greeting element
  if (el) el.textContent = word + "."; // If it exists, show the greeting text
})(); // End of the greeting function
