/* Shared SmartRoute UI helpers — vanilla JS, no framework. */

const STATUS_LABELS = { // Lookup table: raw status codes from the API mapped to the friendly words shown in the UI
  open: "Open", // "open" status shows as Open
  answered: "Answered", // "answered" status shows as Answered
  qualifying: "Qualifying", // "qualifying" status shows as Qualifying (sales details still being collected)
  routed: "Routed", // "routed" status shows as Routed
  review: "In review", // "review" status shows as In review
  taken_over: "Taken over", // "taken_over" status shows as Taken over
  resolved: "Resolved", // "resolved" status shows as Resolved
  completed: "Completed", // "completed" status shows as Completed
  error: "Needs retry", // "error" status shows as Needs retry (the handoff failed)
}; // Ends the status table

const DESTINATION_LABELS = { // Lookup table: destination codes mapped to display names
  crm: "CRM", // crm destination is shown as CRM
  helpdesk: "Support", // helpdesk destination is shown as Support
  review_queue: "Human review", // review_queue destination is shown as Human review
}; // Ends the destination table

const OWNER_LABELS = { // Lookup table: destination codes mapped to the person/team that owns the case
  crm: "Sales representative", // crm cases are owned by a sales representative
  helpdesk: "Support agent", // helpdesk cases are owned by a support agent
  review_queue: "Human review queue", // review_queue cases are owned by the human review queue
}; // Ends the owner table

function escapeHtml(value) { // Helper that makes text safe to insert into HTML (stops injected markup)
  return String(value ?? "") // Turn the value into a string (null/undefined become an empty string)
    .replace(/&/g, "&amp;") // Replace & with its safe HTML form
    .replace(/</g, "&lt;") // Replace < with its safe HTML form
    .replace(/>/g, "&gt;") // Replace > with its safe HTML form
    .replace(/"/g, "&quot;") // Replace double quotes with their safe HTML form
    .replace(/'/g, "&#39;"); // Replace single quotes with their safe HTML form and finish the chain
} // End of escapeHtml

function formatWhen(iso) { // Helper that formats an ISO timestamp as e.g. "Dec 3, 11:00 PM"
  if (!iso) return "—"; // No timestamp given: show a dash
  const date = new Date(iso); // Parse the timestamp into a Date object
  if (Number.isNaN(date.getTime())) return String(iso); // If it is not a valid date, just show the original text
  return date.toLocaleString(undefined, { // Format the date for the visitor's locale
    month: "short", // Show the month as a short name
    day: "numeric", // Show the day of the month as a number
    hour: "numeric", // Show the hour
    minute: "2-digit", // Show the minutes with two digits
  }); // End of the formatting options
} // End of formatWhen

function timeAgo(iso) { // Helper that turns a timestamp into relative text like "5 min ago"
  if (!iso) return ""; // No timestamp: return nothing
  const t = new Date(iso).getTime(); // Convert the timestamp to milliseconds
  if (Number.isNaN(t)) return ""; // Invalid date: return nothing
  const s = Math.max(0, Math.round((Date.now() - t) / 1000)); // Work out how many seconds ago it was (never negative)
  if (s < 60) return "Just now"; // Under a minute: say "Just now"
  const m = Math.round(s / 60); // Convert seconds to minutes
  if (m < 60) return m + " min ago"; // Under an hour: show minutes
  const h = Math.round(m / 60); // Convert minutes to hours
  if (h < 24) return h + " hr ago"; // Under a day: show hours
  const d = Math.round(h / 24); // Convert hours to days
  if (d < 14) return d + (d === 1 ? " day ago" : " days ago"); // Under two weeks: show days, using singular for exactly one
  return formatWhen(iso); // Older than that: show the full date instead
} // End of timeAgo

function statusLabel(status) { // Helper that returns the readable name of a case status
  if (!status) return "Unassigned"; // No status yet: call it "Unassigned"
  return STATUS_LABELS[status] || status; // Use the friendly label, or the raw code if there is no label
} // End of statusLabel

const INTENT_TITLES = { review: "Review request", sales: "Sales inquiry", support: "Support request" }; // Fallback titles for cases that have no real subject, chosen by the case's intent

function caseTitle(item) { // Picks the best title to show for a case in lists and tiles
  if (item.subject && !/^Case /.test(item.subject)) return item.subject; // Use the real subject unless it is just the generic "Case ID" placeholder
  if (item.question) return subjectFromCase({ question: item.question, case_id: item.case_id }); // Otherwise build a short title from the customer's question
  return INTENT_TITLES[item.intent] || subjectFromCase(item); // Otherwise fall back to the intent-based title, then the generic subject
} // End of caseTitle

function priorityCase(cases) { // Picks which case to open first (the newest one that needs attention)
  const t = (c) => Date.parse(c.updated_at || c.created_at || "") || 0; // Small helper that converts a case's date to a sortable number
  const attn = cases.filter((c) => groupOf(c.status) === "attention").sort((x, y) => t(y) - t(x)); // Keep only cases needing attention and sort them newest first
  return (attn[0] || cases[0] || {}).case_id || null; // Return the id of the newest attention case, else the first case, else null
} // End of priorityCase

function destinationLabel(destination) { // Helper that returns the display name of a destination
  if (!destination) return null; // No destination: return null
  return DESTINATION_LABELS[destination] || destination; // Use the friendly name, or the raw code if unknown
} // End of destinationLabel

function ownerLabel(destinationOrOwner) { // Helper that returns the owner's role for a destination
  if (!destinationOrOwner) return null; // Nothing given: return null
  return ( // Return the role name (parenthesis opens the multi-line return)
    OWNER_LABELS[destinationOrOwner] || // Use the owner label if one exists
    destinationOrOwner // Otherwise return the value unchanged
  ); // Close the return expression
} // End of ownerLabel

function speakerLabel(role) { // Helper that names who wrote a message in a conversation
  if (role === "customer") return "Customer"; // Customer messages are labelled Customer
  if (role === "assistant") return "SmartRoute"; // AI replies are labelled SmartRoute
  if (role === "admin") return "Admin"; // Admin replies are labelled Admin
  if (role === "system") return "System"; // Automated messages are labelled System
  return role || "Unknown"; // Anything else: show the raw role, or Unknown
} // End of speakerLabel

function explainRouting(detail) { // Builds a plain-English sentence explaining why a case was routed where it was
  const reason = detail.routing_reason || ""; // Read the routing reason code (empty if missing)
  const destination = destinationLabel(detail.destination); // Look up the friendly destination name
  const map = { // Table of known reason codes and their explanations
    unsupported_faq_no_approved_answer: // Reason: no approved FAQ matched the question
      "Sent to Support because no approved FAQ answered the customer’s question.", // Explanation shown for that reason
    unsupported_faq_high_value_buyer: // Reason: support question from a high-value buyer
      "Sent to Support, and flagged for Sales because the message included a budget.", // Explanation shown for that reason
    sales_qualification: "Kept with Sales while qualification details are collected.", // Reason: sales lead still being qualified
    qualified_crm_lead: "Sent to CRM because the sales lead was fully qualified.", // Reason: lead fully qualified and sent to the CRM
    ambiguous_intent: "Sent to human review because the request was ambiguous.", // Reason: the request was ambiguous
    grounded_faq: "Answered from approved FAQ material — no support case opened.", // Reason: the question was answered from the FAQ
    crm_handoff_failed: "CRM handoff did not acknowledge; no lead was filed.", // Reason: the CRM did not acknowledge the handoff
  }; // End of the reason table
  if (map[reason]) return map[reason]; // If the reason is known, return its explanation
  if (destination && detail.status) { // Otherwise, if we know the destination and status...
    return `Routed to ${destination} (${statusLabel(detail.status)}).`; // ...describe the routing using those
  } // End of that branch
  if (detail.status) return `Current status: ${statusLabel(detail.status)}.`; // Otherwise, if only the status is known, describe that
  return "Routing details are not available for this record."; // Last resort: say details are not available
} // End of explainRouting

function renderQualification(detail) { // Builds the "Lead details for sales" block for sales cases
  const qual = detail.qualification; // Get the qualification data attached to the case
  if (!qual) return ""; // No qualification data: show nothing
  const missing = qual.missing_fields || []; // List of fields the customer has not supplied yet
  const hasValue = // Work out whether there is anything worth showing (multi-line condition begins)
    qual.budget != null || // ...a budget was given, or
    qual.company_size != null || // ...a company size was given, or
    qual.urgency || // ...an urgency was given, or
    qual.contact_on_file || // ...a contact email is on file, or
    missing.length || // ...some fields are still missing, or
    detail.intent === "sales"; // ...the case is a sales case
  if (!hasValue) return ""; // Nothing worth showing: return nothing
  const contact = qual.contact_on_file ? "Yes" : "No"; // Show only Yes/No for contact (the real email is never displayed)
  const rows = [ // Rows to display, each as [label, value]
    ["Budget", qual.budget != null ? String(qual.budget) : "—"], // Budget row ("—" if none)
    ["Company size", qual.company_size != null ? String(qual.company_size) : "—"], // Company size row ("—" if none)
    ["Urgency", qual.urgency || "—"], // Urgency row ("—" if none)
    ["Contact on file", contact], // Contact-on-file row
    ["Still needed", missing.length ? missing.join(", ") : "None"], // Still-needed row ("None" when nothing is missing)
  ]; // End of the rows list
  // Return the HTML for the block (template string; the HTML lines inside are not commented individually)
  return `
    <p class="section-label">Lead details for sales</p>
    <dl class="meta-grid">
      ${rows // Start inserting generated HTML here (expression inside the template)
        .map( // Loop over every row
          // Turn each row into a small HTML tile (template string for one tile)
          ([label, value]) => `
        <div class="meta-item">
          <dt>${escapeHtml(label)}</dt>
          <dd>${escapeHtml(value)}</dd>
        </div>` // End of one tile's HTML
        ) // End of the loop callback
        // Join all tiles into one string and finish the insertion
        .join("")}
    </dl>
  `; // End of the HTML template
} // End of renderQualification

function subjectFromCase(item) { // Helper that creates a short subject line for a case
  if (item.subject) return item.subject; // Use the stored subject if there is one
  if (item.question) { // Otherwise, if there is a customer question...
    const text = item.question.trim(); // ...trim whitespace from it
    return text.length > 72 ? `${text.slice(0, 69).trim()}…` : text; // ...and cut it to 72 characters with an ellipsis if it is longer
  } // End of the question branch
  return `Case ${item.case_id || "unknown"}`; // Last resort: "Case <id>"
} // End of subjectFromCase

async function loadHealth(badgeId = "providerBadge") { // Asks the server for its health info and shows the AI provider name in the badge
  try { // Start a try block so network errors do not crash the page
    const health = await fetch("/health").then((r) => r.json()); // Request /health and parse the JSON reply
    const badge = document.getElementById(badgeId); // Find the badge element on the page
    if (badge) { // If the badge exists...
      badge.textContent = health.provider_mode || "mock"; // ...show the provider mode (defaults to "mock")
    } // End of the badge check
    return health; // Return the health data to the caller
  } catch (_err) { // If anything failed...
    return null; // ...return null instead of crashing
  } // End of the catch block
} // End of loadHealth

function setActiveNav() { // Highlights the current page's link in the sidebar navigation
  const path = window.location.pathname.replace(/\/$/, "") || "/"; // Get the current URL path without a trailing slash
  document.querySelectorAll("[data-nav]").forEach((link) => { // Loop over every navigation link
    const target = link.getAttribute("data-nav"); // Read which path this link points to
    const active = // Decide whether this link is the current page (multi-line condition begins)
      (target === "/ui" && (path === "/" || path === "/ui")) || // The "/ui" link is active on both "/" and "/ui"
      path === target; // Every other link is active when its path matches exactly
    link.classList.toggle("is-active", active); // Add or remove the "is-active" style class
    if (active) link.setAttribute("aria-current", "page"); // Mark the active link as the current page for screen readers
    else link.removeAttribute("aria-current"); // Otherwise remove that marker
  }); // End of the link loop
} // End of setActiveNav

document.addEventListener("DOMContentLoaded", setActiveNav); // Run setActiveNav once the page has loaded

function initStatusTabs() { // Old helper that wires tab buttons to a hidden <select> (no longer used by the current pages)
  document.querySelectorAll(".tabs[data-select]").forEach((tabs) => { // Find every tab group that points at a select
    const select = document.getElementById(tabs.dataset.select); // Look up the select element it controls
    if (!select) return; // Skip if the select does not exist
    const form = select.closest("form"); // Find the form the select belongs to
    const sync = () => { // Function that highlights the tab matching the select's value
      tabs.querySelectorAll(".tab").forEach((tab) => { // Loop over the tabs in the group
        tab.classList.toggle("is-active", tab.dataset.value === select.value); // Mark the tab active when its value equals the select's value
      }); // End of the tab loop
    }; // End of sync
    tabs.addEventListener("click", (event) => { // When the tab group is clicked...
      const tab = event.target.closest(".tab"); // ...find which tab was clicked
      if (!tab) return; // Ignore clicks that were not on a tab
      select.value = tab.dataset.value; // Copy the tab's value into the select
      sync(); // Update the highlighted tab
      if (form) form.requestSubmit(); // Submit the form so the list refreshes
    }); // End of the click handler
    select.addEventListener("change", sync); // Keep tabs in sync when the select changes
    form?.addEventListener("reset", () => setTimeout(sync)); // Re-sync the tabs after the form is reset
    document.getElementById("clearFilters")?.addEventListener("click", () => setTimeout(sync)); // Re-sync the tabs after "Clear filters" is clicked
    sync(); // Highlight the correct tab on first load
  }); // End of the tab-group loop
} // End of initStatusTabs

document.addEventListener("DOMContentLoaded", initStatusTabs); // Run initStatusTabs once the page has loaded

const LOGO_SVG = "<svg class=\"logo-svg\" role=\"img\" aria-label=\"SmartRoute AI logo\" viewBox=\"0 0 376 295\" fill=\"none\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M205.926 24.1067C212.447 23.2704 225.052 25.2449 231.542 27.0393C261.145 35.2251 286.398 54.4425 301.955 80.8958C323.067 116.795 306.11 140.009 266.452 141.952C232.032 143.639 205.31 134.135 172.901 125.371C173.751 129.902 174.225 135.332 174.913 139.981C175.95 146.843 177.337 153.649 179.068 160.369C186.825 190.402 203.1 219.626 239.124 211.591C242.302 210.882 246.951 208.724 249.237 206.337C257.212 197.568 260.243 185.543 266.388 175.237C279.11 153.895 295.18 147.27 318.295 141.289C318.942 145.655 321.03 156.413 322.237 160.601C305.097 164.799 293.815 168.717 283.848 184.147C277.375 195.003 274.045 207.296 266.015 217.009C257.942 226.768 246.315 231.3 233.872 232.176C170.729 236.621 157.142 166.949 152.945 119.433C145.279 117.971 136.548 115.371 128.331 113.882C87.1378 106.417 64.199 114.48 28.5107 133.856C26.1875 128.651 22.2315 121.45 19.5791 116.225C22.4328 115.009 26.0523 113.038 28.9043 111.642C36.1028 108.119 43.0954 104.579 50.4736 101.44C73.8251 91.5046 98.1687 89.7511 123.111 93.1975C133.001 94.564 142.044 96.7108 151.764 98.9475C151.121 78.2745 151.841 59.1863 166.213 42.2112C176.321 30.2725 190.646 25.1964 205.926 24.1067ZM235.04 48.6809C218.416 42.2054 194.281 39.9986 181.239 54.7893C170.242 67.2621 170.378 87.0919 171.415 102.796C171.45 103.356 171.493 103.916 171.545 104.475C200.948 113.288 231.8 123.211 262.787 122.57C270.237 122.415 288.287 120.89 291.147 111.909C292.89 106.432 288.607 97.0648 285.88 92.1985C279.207 80.4018 270.14 70.1302 259.265 62.0442C257.57 60.7612 254.492 58.2326 252.367 58.1448C249.196 55.0379 245.234 52.9559 240.993 51.7347C239.018 49.986 237.458 49.6226 235.04 48.6809Z\" fill=\"#F0531C\"/><path d=\"M240.993 51.7345C245.234 52.9557 249.197 55.0375 252.368 58.1445C258.967 65.6625 259.568 73.438 256.73 82.6655C260.205 85.8467 263.478 90.1447 266.195 93.9902C266.27 95.1515 266.225 96.5205 266.215 97.7002C263.068 103.677 257.035 102.017 251.783 100.118C247.96 108.916 245.293 113.882 234.519 109.959C233.856 109.718 233.287 109.351 232.648 109.583C232.379 111.334 231.012 112.368 229.747 113.689C229.2 113.049 227.44 111.178 227.422 110.497C227.836 109.98 229.297 108.138 229.543 107.617C231.378 103.732 232.445 99.1197 235.292 95.8255C236.203 94.7702 237.884 94.7732 238.16 93.2492C236.964 92.2055 234.618 92.4977 232.913 92.498C230.979 90.6842 227.9 81.9878 226.759 79.0347C221.847 86.8887 220.709 86.6562 223.612 95.5682C222.28 96.735 222.038 97.2232 221.24 98.7982C218.813 96.4087 214.781 91.6252 211.612 95.962C210.293 97.7685 212.173 99.254 213.37 100.344C217.24 103.825 218.093 109.278 211.481 110.04C204.414 110.854 195.367 103.206 192.517 97.1155C191.183 94.2655 190.641 88.9967 190.243 85.7682C185.699 85.2012 182.007 86.6232 178.373 82.7432C170.633 74.4795 177.4 62.3417 188.164 62.8005C193.547 63.0297 197.685 67.0575 201.068 70.8928C211.242 66.1853 229.087 62.4915 230.813 78.274C231.065 80.5788 234.019 86.0508 234.9 88.6707C239.991 88.6997 243.081 90.5045 241.368 96.1227C237.032 99.7765 236.817 100.402 234.309 105.558C244.737 110.444 245.28 104.888 248.912 97.2847C250.22 94.5457 258.72 98.6392 260.595 97.987C266.665 95.874 254.22 87.1217 253.315 84.2632C252.57 81.5742 254.165 77.4293 254.408 74.439C254.605 72.234 254.373 70.0112 253.723 67.895C252.36 63.4157 249.254 59.673 245.103 57.51C241.351 55.5445 237.773 55.214 233.783 56.5312C229.166 58.0557 224.607 60.481 222.255 64.9127C221.115 64.463 219.201 63.8782 219.324 62.4647C219.42 61.37 220.165 60.5147 220.902 59.7795C224.967 55.7252 230.59 53.2862 236.083 51.895C236.829 51.7102 240.126 51.7327 240.993 51.7345Z\" fill=\"#09332C\"/><path class=\"wheel\" d=\"M124.816 176.812C135.837 176.748 146.982 181.774 154.776 189.511C162.329 197.019 166.584 207.222 166.606 217.871C166.561 231.303 161.208 244.174 151.713 253.675C144.801 260.565 133.186 266.523 123.312 266.493L123.12 266.5C100.343 267.025 79.7583 248.885 79.3709 225.69C78.9437 200.105 95.8552 177.481 122.744 176.881C123.434 176.841 124.125 176.818 124.816 176.812ZM137.801 237.189C151.227 219.871 139.901 195.823 117.145 198.158C117.096 198.173 117.047 198.187 116.998 198.202C111.944 198.562 105.78 201.902 102.547 205.845C93.793 216.522 93.2377 232.651 104.429 241.922C109.214 245.885 116.786 248.033 122.926 246.826C129.276 245.356 133.182 243.146 137.801 237.189Z\" fill=\"#09332C\"/><path class=\"wheel\" d=\"M327.373 179.744C351.593 179.814 371.168 199.503 371.1 223.721C371.03 247.94 351.342 267.518 327.125 267.453C302.905 267.385 283.325 247.694 283.392 223.473C283.46 199.253 303.153 179.674 327.373 179.744ZM327.225 199.202C314.018 199.684 303.693 210.769 304.15 223.977C304.608 237.186 315.67 247.53 328.88 247.1C342.125 246.669 352.505 235.567 352.048 222.322C351.59 209.077 340.468 198.718 327.225 199.202Z\" fill=\"#09332C\"/><path d=\"M143.397 37.3543C147.005 36.5865 159.732 38.1952 163.985 38.6132L162.988 42.396C146.44 40.092 129.743 40.0007 116.196 51.1352C109.309 56.795 106.828 63.5068 103.935 71.6115C102.998 74.4653 101.12 85.9602 100.082 86.8812C99.1063 87.0682 97.8723 86.7165 96.8698 86.506C97.3428 84.3492 97.4965 81.8585 97.95 79.6198C103.472 52.361 115.636 40.3753 143.397 37.3543Z\" fill=\"#09332C\"/><path d=\"M92.8555 119.018C93.8812 118.948 95.2575 119.09 96.3142 119.168C95.6617 125.703 95.7637 146.361 93.114 150.768C90.6902 154.8 86.1967 156.265 83.5197 161.69C81.1755 166.44 80.0397 173.239 82.783 177.985C83.7625 179.68 85.4615 181.273 86.0927 183.105C85.7995 183.828 85.559 183.838 84.8733 184.359C84.285 184.686 84.1568 184.706 83.4973 184.881C82.6508 184.635 81.9077 183.762 81.3827 183.075C75.5947 175.502 76.5845 166.882 80.7925 158.867C83.168 154.343 86.3032 152.052 90.273 148.941C90.5655 147.464 90.7385 144.582 90.874 142.98C91.2067 139.348 91.4812 135.71 91.6972 132.07C91.9267 127.611 91.91 123.379 92.8555 119.018Z\" fill=\"#09332C\"/><path d=\"M188.843 144.689C191.654 145.157 196.672 146.967 199.762 147.712C204.66 148.893 208.494 149.282 213.5 149.898C213.456 151.211 213.462 152.145 213.15 153.437L212.806 153.568C211.958 153.548 211.112 153.483 210.271 153.373C206.497 152.916 189.475 149.952 187.735 147.727C187.581 146.608 188.218 145.574 188.843 144.689Z\" fill=\"#09332C\"/></svg>"; // The SmartRoute logo as inline SVG markup (ribbon in orange, car in dark green, wheels tagged for the spinning animation)

document.addEventListener("DOMContentLoaded", () => { // When the page has loaded...
  document.querySelectorAll(".brand").forEach((brand) => { // ...find every ".brand" element (sidebar brand and page heading)
    brand.innerHTML = // Replace its content with a link containing the logo and the name
      '<a href="/ui" title="Start a new session" aria-label="SmartRoute AI, start a new session">' + // Link to the new-session page with an accessible label
      '<span class="logo-mark">' + LOGO_SVG + "</span>SmartRoute AI</a>"; // Logo wrapper plus the text "SmartRoute AI"
  }); // End of the brand loop
  document.querySelectorAll(".spark").forEach((el) => { // Find every ".spark" element (the big logo on the chat page)
    el.innerHTML = LOGO_SVG; // Fill it with the logo SVG
  }); // End of the spark loop
}); // End of the load handler

/* CRM summary tiles on Cases and Admin */
const STATUS_GROUPS = [ // The four status groups shown in the summary tiles
  { key: "attention", label: "Needs attention", color: "var(--fiery)", statuses: ["open", "qualifying", "review", "error"] }, // Group 1: cases that need a person's attention
  { key: "routed", label: "With an owner", color: "var(--pumpkin)", statuses: ["routed", "taken_over"] }, // Group 2: cases that already have an owner
  { key: "done", label: "Wrapped up", color: "var(--norfolk)", statuses: ["resolved", "completed"] }, // Group 3: cases that are finished
  { key: "unknown", label: "No status yet", color: "var(--line-strong)", statuses: [] }, // Group 4: cases with no status yet
]; // End of the groups list

const DEST_ROWS = [ // The destination rows shown in the "Where cases go" tile
  { key: "crm", label: "CRM · Sales", color: "var(--fiery)" }, // Row for CRM / sales
  { key: "helpdesk", label: "Support", color: "var(--pumpkin)" }, // Row for support
  { key: "review_queue", label: "Human review", color: "var(--norfolk)" }, // Row for human review
  { key: "none", label: "Not routed yet", color: "var(--line-strong)" }, // Row for cases not routed anywhere yet
]; // End of the destination rows

function groupOf(status) { // Returns which status group a status belongs to
  const g = STATUS_GROUPS.find((x) => x.statuses.includes(status)); // Find the group whose statuses list contains this status
  return g ? g.key : "unknown"; // Return that group's key, or "unknown" when none matches
} // End of groupOf

function caseOpenHandler(caseId) { // Opens a case when a tile item is clicked
  const row = document.querySelector('.case-row[data-case-id="' + (window.CSS && CSS.escape ? CSS.escape(caseId) : caseId) + '"]'); // Look for that case's row in the inbox list (escaping the id safely)
  if (row) { // If the row exists on this page...
    row.click(); // ...click it so the case opens
    row.scrollIntoView({ block: "nearest", behavior: "smooth" }); // ...and scroll it into view
  } else { // Otherwise...
    window.location.href = "/cases?case=" + encodeURIComponent(caseId); // ...go to the Cases page with that case in the URL
  } // End of the if/else
} // End of caseOpenHandler

const __counts = new Map(); // Remembers the last number shown for each counter so it only animates when the value changes
function animateCounts(root) { // Counts numbers up from their old value to their new value
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return; // Skip the animation if the visitor asked for reduced motion
  root.querySelectorAll(".tile-value, .rep-card strong, .rep-donut-hole strong").forEach((el, i) => { // Loop over every big number inside the given container
    const end = parseInt(el.textContent, 10); // Read the target number from the text
    if (Number.isNaN(end)) return; // Skip elements that do not contain a number
    const key = (root.id || root.className) + ":" + el.className + ":" + i; // Build a unique key for this counter
    const from = __counts.has(key) ? __counts.get(key) : 0; // Start from the previously shown value (or 0 the first time)
    __counts.set(key, end); // Remember the new value
    if (from === end) return; // Nothing changed, so no animation is needed
    const t0 = performance.now(), dur = 700; // Record the start time and the animation length (700 ms)
    const step = (now) => { // Function run on every animation frame
      const p = Math.min(1, (now - t0) / dur); // Work out progress from 0 to 1
      el.textContent = Math.round(from + (end - from) * (1 - Math.pow(1 - p, 3))); // Show the in-between number using an ease-out curve
      if (p < 1) requestAnimationFrame(step); // Keep animating until progress reaches 1
    }; // End of the frame function
    requestAnimationFrame(step); // Start the animation on the next frame
  }); // End of the counter loop
} // End of animateCounts

function renderStats(root, cases) { // Draws the four summary tiles from the list of cases
  const firstPaint = !root.dataset.painted; // Check whether this is the first time the tiles are drawn
  root.dataset.painted = "1"; // Remember that they have been drawn
  root.classList.toggle("enter", firstPaint); // Turn on the entrance animation class only on the first draw
  const total = cases.length; // Total number of cases
  const groups = Object.fromEntries(STATUS_GROUPS.map((g) => [g.key, 0])); // Start a counter at 0 for each status group
  cases.forEach((c) => { groups[groupOf(c.status)] += 1; }); // Add one to the group each case belongs to
  const dest = { crm: 0, helpdesk: 0, review_queue: 0, none: 0 }; // Start a counter at 0 for each destination
  cases.forEach((c) => { dest[c.destination in dest ? c.destination : "none"] += 1; }); // Add one to each case's destination (unknown ones count as "none")
  const routedTotal = total - dest.none; // Cases routed somewhere = total minus not-routed

  // donut: cumulative conic segments
  let acc = 0; // Running total used to place each segment
  const stops = STATUS_GROUPS.map((g) => { // Build one gradient stop for each status group
    const start = total ? (acc / total) * 100 : 0; // Where this segment starts, as a percentage
    acc += groups[g.key]; // Move the running total forward by this group's count
    const end = total ? (acc / total) * 100 : 0; // Where this segment ends, as a percentage
    return g.color + " " + start + "% " + end + "%"; // Return the colour with its start and end percentages
  }); // End of the stops list
  const donut = total ? "conic-gradient(" + stops.join(", ") + ")" : "conic-gradient(var(--line) 0 100%)"; // Build the donut's CSS gradient (grey ring when there are no cases)

  const legend = STATUS_GROUPS.map( // Build the legend list next to the donut
    (g) => '<li><span class="dot" style="background:' + g.color + '"></span><span>' + g.label + '</span><b>' + groups[g.key] + "</b></li>" // One legend row per group: coloured dot, label and count
  ).join(""); // Join all rows into one string

  const destRows = DEST_ROWS.map((d) => { // Build the bars for the "Where cases go" tile
    const pct = total ? Math.round((dest[d.key] / total) * 100) : 0; // Work out this destination's share of all cases as a percentage
    return '<div class="split-row"><div class="split-head"><span>' + d.label + "</span><span><b>" + dest[d.key] + '</b> <em>' + pct + '%</em></span></div>' + // Row heading with the destination name, count and percentage
      '<div class="bar"><span style="width:' + pct + "%;background:" + d.color + '"></span></div></div>'; // The coloured bar whose width equals that percentage
  }).join(""); // Join all rows into one string

  const timeKey = (c) => Date.parse(c.updated_at || c.created_at || "") || 0; // Helper that converts a case's date to a sortable number
  const recent = cases.filter((c) => groupOf(c.status) !== "attention" && c.destination).sort((x, y) => timeKey(y) - timeKey(x)).slice(0, 3); // Three most recent cases that are already routed or finished
  const attn = cases.filter((c) => groupOf(c.status) === "attention").slice(0, 3); // First three cases that need attention

  const item = (c) => // Builds one clickable row for the "Needs attention" tile
    '<li><button type="button" class="tile-item" data-open-case="' + escapeHtml(c.case_id) + '">' + // Button that carries the case id so clicking can open it
    '<span class="tile-item-main"><b>' + escapeHtml(caseTitle(c)) + "</b><small>" + escapeHtml(c.case_id) + // Case title and the id with its date
    (c.updated_at || c.created_at ? " · " + escapeHtml(formatWhen(c.updated_at || c.created_at)) : "") + "</small></span>" + // Add the date after the id when one exists
    '<span class="pill pill-' + escapeHtml(c.status || "unknown") + '">' + escapeHtml(statusLabel(c.status)) + '</span><span class="tile-chev" aria-hidden="true">›</span></button></li>'; // Status badge and the arrow that hints the row is clickable
  const routedItem = (c) => // Builds one clickable row for the "Recently routed" tile
    '<li><button type="button" class="tile-item" data-open-case="' + escapeHtml(c.case_id) + '">' + // Button that carries the case id so clicking can open it
    '<span class="tile-item-main"><b>' + escapeHtml(caseTitle(c)) + "</b><small>Routed to " + escapeHtml(destinationLabel(c.destination)) + " · " + escapeHtml(c.case_id) + "</small></span>" + // Case title and where it was routed
    '<span class="tile-chev" aria-hidden="true">›</span></button></li>'; // Arrow that hints the row is clickable

  root.innerHTML = // Write all four tiles into the page
    '<article class="tile"><header class="tile-head"><span class="tile-title">Total cases</span></header>' + // Tile 1 header: "Total cases"
    '<strong class="tile-value">' + total + "</strong>" + // Tile 1 big number
    '<div class="donut-row"><div class="donut" style="background:' + donut + '" aria-hidden="true"></div><ul class="legend">' + legend + "</ul></div></article>" + // Tile 1 donut chart and legend

    '<article class="tile"><header class="tile-head"><span class="tile-title">Where cases go</span><span class="tile-sub">' + routedTotal + " of " + total + " routed</span></header>" + // Tile 2 header: "Where cases go" with the routed count
    '<div class="split">' + destRows + "</div></article>" + // Tile 2 bars

    '<article class="tile"><header class="tile-head"><span class="tile-title">Recently routed</span></header>' + // Tile 3 header: "Recently routed"
    (recent.length ? '<ul class="tile-list">' + recent.map(routedItem).join("") + "</ul>" : '<p class="tile-empty">Nothing routed or wrapped up yet.</p>') + "</article>" + // Tile 3 list, or a message when nothing is routed yet

    '<article class="tile tile-attn"><header class="tile-head"><span class="tile-title">Needs attention</span>' + // Tile 4 header: "Needs attention"
    '<span class="tile-flag' + (groups.attention ? " is-on" : "") + '">' + groups.attention + "</span></header>" + // Tile 4 count badge (highlighted when above zero)
    (attn.length ? '<ul class="tile-list">' + attn.map(item).join("") + "</ul>" : '<p class="tile-empty">All clear. Nothing is waiting on you.</p>') + "</article>"; // Tile 4 list, or an "all clear" message

  root.querySelectorAll("[data-open-case]").forEach((btn) => { // Find every clickable tile row
    btn.addEventListener("click", () => caseOpenHandler(btn.dataset.openCase)); // Make clicking it open that case
  }); // End of the click wiring
  animateCounts(root); // Start the number count-up animation
} // End of renderStats

async function refreshStats() { // Fetches the cases and redraws the summary tiles
  const root = document.querySelector("[data-stats]"); // Find the tiles container on the page
  if (!root) return; // If this page has no tiles, do nothing
  try { // Start a try block so network errors are ignored
    const response = await fetch("/api/cases"); // Request the list of cases
    if (!response.ok) return; // Stop if the server returned an error
    const cases = (await response.json()).cases || []; // Read the cases from the reply
    const sig = JSON.stringify(cases); // Make a fingerprint of the data
    if (root.dataset.sig === sig) return; // If nothing changed since the last draw, do nothing (avoids flicker)
    root.dataset.sig = sig; // Remember the new fingerprint
    renderStats(root, cases); // Redraw the tiles
  } catch (_err) { // If anything failed...
    /* leave tiles as they were */
  } // End of the catch block
} // End of refreshStats
document.addEventListener("DOMContentLoaded", refreshStats); // Draw the tiles when the page has loaded
document.addEventListener("visibilitychange", () => { // Redraw them whenever the browser tab becomes visible again
  if (document.visibilityState === "visible") refreshStats(); // Only refresh when the tab is visible
}); // End of the visibility handler

/* Dropdown filters apply immediately */
document.addEventListener("change", (event) => { // When any control on the page changes...
  const select = event.target.closest && event.target.closest(".case-filters select"); // Check whether it was a dropdown inside the filter form
  if (select && select.form) select.form.requestSubmit(); // If so, submit the form so the list updates immediately
}); // End of the change handler
