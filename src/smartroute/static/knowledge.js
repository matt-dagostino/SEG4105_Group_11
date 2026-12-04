let faqs = []; // All FAQ entries loaded from the server
let selectedFaqId = null; // The id of the FAQ currently being edited (null when adding a new one)

function token() { // Returns the admin token typed in the page
  return document.getElementById("token").value.trim(); // Read the token input and trim spaces
} // End of token

function authHeaders(json = false) { // Builds the HTTP headers for admin requests
  const headers = { "X-Admin-Token": token() }; // Always send the admin token
  if (json) headers["Content-Type"] = "application/json"; // Add the JSON content type for requests with a JSON body
  return headers; // Return the headers
} // End of authHeaders

function linesToList(value) { // Turns multi-line text into a clean list (one item per line)
  return String(value || "") // Convert the value to a string (empty if missing)
    .split(/\n+/) // Split it at line breaks
    .map((line) => line.trim()) // Trim spaces from every line
    .filter(Boolean); // Drop empty lines
} // End of linesToList

function listToLines(values) { // Turns a list back into multi-line text for a text box
  return (values || []).join("\n"); // Join the items with line breaks (empty list if missing)
} // End of listToLines

function showResult(ok, text) { // Shows a success/error message under the form
  const box = document.getElementById("faqResult"); // Find the message box
  box.hidden = false; // Make it visible
  box.className = ok ? "state-box" : "state-box error"; // Use the error style unless the action succeeded
  box.textContent = text; // Put the message text in the box
} // End of showResult

function renderFaqRow(item) { // Builds the HTML for one FAQ row in the list
  const selected = item.faq_id === selectedFaqId ? " is-selected" : ""; // Add the "selected" class when this row is being edited
  const preview = (item.answer || "").trim(); // Get the answer text without extra spaces
  const short = preview.length > 110 ? `${preview.slice(0, 107).trim()}…` : preview; // Shorten long answers to 110 characters with an ellipsis
  // Return the row's HTML (template string; its HTML lines are not commented individually)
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
  `; // End of the row HTML
} // End of renderFaqRow

function paintList() { // Draws the (filtered) FAQ list
  const root = document.getElementById("faqList"); // Find the list container
  const query = (document.getElementById("faqSearch").value || "").trim().toLowerCase(); // Read the search text in lower case
  const filtered = !query // Choose which FAQs to show (multi-line expression begins)
    ? faqs // With no search text, show every FAQ
    : faqs.filter((item) => { // Otherwise keep only FAQs that match the search
        const blob = [ // Join the searchable fields into one list...
          item.faq_id, // ...the id
          item.title, // ...the title
          item.phrase, // ...the match phrase
          item.answer, // ...the answer
          ...(item.paraphrases || []), // ...and every paraphrase
        ] // End of the field list
          .join(" ") // Join them into one string
          .toLowerCase(); // Make it lower case for a case-insensitive match
        return blob.includes(query); // Keep the FAQ when the text contains the search
      }); // End of the filter callback

  if (!filtered.length) { // If nothing matches...
    root.innerHTML = `<div class="state-box">No FAQ entries match.</div>`; // ...show a "no entries" notice
    return; // ...and stop
  } // End of the empty check
  root.innerHTML = filtered.map(renderFaqRow).join(""); // Turn every FAQ into a row and insert them
  root.querySelectorAll(".faq-row").forEach((row) => { // Loop over the rows just inserted
    row.addEventListener("click", () => editFaq(row.dataset.faqId)); // Open the clicked FAQ for editing
  }); // End of the row loop
} // End of paintList

function resetForm() { // Clears the form so a new FAQ can be added
  selectedFaqId = null; // Forget the FAQ being edited
  document.getElementById("editingId").value = ""; // Clear the hidden "editing" id
  document.getElementById("faqId").value = ""; // Clear the id field
  document.getElementById("faqId").disabled = false; // Allow typing an id again
  document.getElementById("faqTitle").value = ""; // Clear the title
  document.getElementById("faqPhrase").value = ""; // Clear the match phrase
  document.getElementById("faqParaphrases").value = ""; // Clear the paraphrases
  document.getElementById("faqExclude").value = ""; // Clear the exclude phrases
  document.getElementById("faqAnswer").value = ""; // Clear the answer
  document.getElementById("formHeading").textContent = "Add FAQ entry"; // Set the form heading to "Add FAQ entry"
  document.getElementById("saveFaqBtn").textContent = "Save to knowledge base"; // Set the save button text
  document.getElementById("deleteFaqBtn").hidden = true; // Hide the Delete button
  document.getElementById("faqResult").hidden = true; // Hide any old message
  paintList(); // Redraw the list so no row looks selected
} // End of resetForm

function editFaq(faqId) { // Loads one FAQ into the form for editing
  const item = faqs.find((faq) => faq.faq_id === faqId); // Find the FAQ by its id
  if (!item) return; // Do nothing if it does not exist
  selectedFaqId = faqId; // Remember which FAQ is being edited
  document.getElementById("editingId").value = item.faq_id; // Store its id in the hidden field
  document.getElementById("faqId").value = item.faq_id; // Show its id
  document.getElementById("faqId").disabled = true; // Lock the id (it cannot be changed)
  document.getElementById("faqTitle").value = item.title || ""; // Fill in the title
  document.getElementById("faqPhrase").value = item.phrase || ""; // Fill in the match phrase
  document.getElementById("faqParaphrases").value = listToLines(item.paraphrases); // Fill in the paraphrases (one per line)
  document.getElementById("faqExclude").value = listToLines(item.exclude); // Fill in the exclude phrases (one per line)
  document.getElementById("faqAnswer").value = item.answer || ""; // Fill in the approved answer
  document.getElementById("formHeading").textContent = "Edit FAQ entry"; // Set the form heading to "Edit FAQ entry"
  document.getElementById("saveFaqBtn").textContent = "Update knowledge base"; // Set the save button text to "Update"
  document.getElementById("deleteFaqBtn").hidden = false; // Show the Delete button
  document.getElementById("faqResult").hidden = true; // Hide any old message
  paintList(); // Redraw the list so this row looks selected
} // End of editFaq

async function loadFaqs() { // Loads all FAQ entries from the server
  const root = document.getElementById("faqList"); // Find the list container
  root.innerHTML = `<div class="state-box">Loading knowledge base…</div>`; // Show a loading message
  try { // Start a try block to catch network problems
    const response = await fetch("/api/admin/faqs", { // Ask the server for the FAQs
      headers: token() ? { "X-Admin-Token": token() } : {}, // Send the token when one is entered
    }); // End of the request options
    const payload = await response.json(); // Read the JSON reply
    if (!response.ok) { // If the server refused...
      root.innerHTML = `<div class="state-box error">${escapeHtml(payload.error || "Unable to load FAQs")}</div>`; // ...show the error message
      return; // ...and stop
    } // End of the error check
    faqs = payload.faqs || []; // Remember the FAQs from the reply
    paintList(); // Draw the list
  } catch (_err) { // If the network request failed...
    root.innerHTML = `<div class="state-box error">Network error while loading FAQs.</div>`; // ...show a network error
  } // End of the catch block
} // End of loadFaqs

document.getElementById("refreshBtn").addEventListener("click", loadFaqs); // "Refresh" reloads the FAQs
document.getElementById("newFaqBtn").addEventListener("click", resetForm); // "New" clears the form for a new FAQ
document.getElementById("faqSearch").addEventListener("input", paintList); // Filter the list as the visitor types in the search box

document.getElementById("faqForm").addEventListener("submit", async (event) => { // When the FAQ form is submitted...
  event.preventDefault(); // Stop the page reloading
  if (!token()) { // If no admin token is entered...
    showResult(false, "Enter an admin token to save knowledge."); // ...show an error
    return; // ...and stop
  } // End of the check
  const editingId = document.getElementById("editingId").value.trim(); // Read the id of the FAQ being edited (empty for a new one)
  const body = { // Build the data sent to the server
    faq_id: editingId || document.getElementById("faqId").value.trim() || null, // The id: existing one, or the typed one, or null to auto-generate
    title: document.getElementById("faqTitle").value.trim(), // The title
    phrase: document.getElementById("faqPhrase").value.trim(), // The match phrase
    answer: document.getElementById("faqAnswer").value.trim(), // The approved answer
    paraphrases: linesToList(document.getElementById("faqParaphrases").value), // The paraphrases as a list
    exclude: linesToList(document.getElementById("faqExclude").value), // The exclude phrases as a list
  }; // End of the data
  const response = await fetch("/api/admin/faqs", { // Send it to the server
    method: "POST", // Use the POST method
    headers: authHeaders(true), // Send the token and JSON headers
    body: JSON.stringify(body), // Send the data as JSON
  }); // End of the request
  const payload = await response.json(); // Read the JSON reply
  if (!response.ok) { // If the server refused...
    showResult(false, payload.error || "Save failed"); // ...show its error message
    return; // ...and stop
  } // End of the error check
  showResult(true, `Saved ${payload.faq_id}. The assistant will use this answer on matching questions.`); // Tell the admin the FAQ was saved
  await loadFaqs(); // Reload the FAQ list
  editFaq(payload.faq_id); // Keep the saved FAQ open for editing
}); // End of the submit handler

document.getElementById("deleteFaqBtn").addEventListener("click", async () => { // When "Delete" is clicked...
  const faqId = document.getElementById("editingId").value.trim(); // Read the id of the FAQ being edited
  if (!faqId) return; // Do nothing if none is open
  if (!token()) { // If no admin token is entered...
    showResult(false, "Enter an admin token to delete knowledge."); // ...show an error
    return; // ...and stop
  } // End of the check
  if (!window.confirm(`Delete ${faqId} from the knowledge base?`)) return; // Ask for confirmation and stop if cancelled
  const response = await fetch(`/api/admin/faqs/${encodeURIComponent(faqId)}`, { // Send the delete request
    method: "DELETE", // Use the DELETE method
    headers: authHeaders(), // Send the token
  }); // End of the request
  const payload = await response.json(); // Read the JSON reply
  if (!response.ok) { // If the server refused...
    showResult(false, payload.error || "Delete failed"); // ...show its error message
    return; // ...and stop
  } // End of the error check
  resetForm(); // Clear the form
  showResult(true, `Deleted ${faqId}.`); // Tell the admin the FAQ was deleted
  await loadFaqs(); // Reload the FAQ list
}); // End of the delete handler

loadHealth(); // Show the AI provider name in the badge
loadFaqs(); // Load the FAQ list when the page opens
