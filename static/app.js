const $ = (selector) => document.querySelector(selector);

function setText(selector, value) {
  $(selector).textContent = value;
}

function pretty(data) {
  if (typeof data === "string") return data;
  return JSON.stringify(data, null, 2);
}

async function api(path, options = {}) {
  const response = await fetch(path, options);
  const contentType = response.headers.get("content-type") || "";
  const body = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    throw new Error(pretty(body));
  }

  return body;
}

async function refreshStatus() {
  try {
    const health = await api("/health");
    setText("#health-counter", `SERVER: ${health.ok ? "ONLINE" : "BAD"}`);
    setText("#twilio-counter", `TWILIO: ${health.twilio_configured ? "READY" : "LOCKED"}`);
    setText("#tts-counter", `TTS: ${health.supertonic_available ? "SUPERTONIC" : "FALLBACK"}`);
  } catch (error) {
    setText("#health-counter", "SERVER: OFFLINE");
    setText("#twilio-counter", "TWILIO: ????");
    setText("#tts-counter", "TTS: ????");
  }

  try {
    const csv = await api("/api/csv");
    setText("#csv-counter", `CSV ROWS: ${String(csv.row_count).padStart(4, "0")}`);
    renderCsvRows(csv.sample_rows);
  } catch (error) {
    setText("#csv-counter", "CSV ROWS: FAIL");
  }
}

function renderCsvRows(rows) {
  const container = $("#csv-rows");
  container.innerHTML = "";

  rows.forEach((row) => {
    const line = document.createElement("div");
    line.className = "row";
    line.innerHTML = `<div class="cell">${escapeHtml(row.mot_cle)}</div><div class="cell">${escapeHtml(row.reponse)}</div>`;
    container.appendChild(line);
  });
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

async function askPhase1() {
  const message = $("#phase1-input").value;
  setText("#phase1-output", "Consulting Lambda-style CSV backend...");

  try {
    const result = await api("/api/phase1/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
    });
    setText("#phase1-output", `${result.response}\n\nSOURCE: ${result.source}`);
  } catch (error) {
    setText("#phase1-output", `ERROR:\n${error.message}`);
  }
}

async function generateSmsLine() {
  const message = $("#grok-input").value;
  setText("#grok-output", "Calling Grok backend route...");

  try {
    const result = await api("/api/phase2/sms-line", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
    });
    setText("#grok-output", `${result.message}\n\nSOURCE: ${result.source}`);
  } catch (error) {
    setText("#grok-output", `ERROR:\n${error.message}`);
  }
}

async function sendOutboundSms() {
  setText("#grok-output", "Posting to /send-crashout...");

  try {
    const result = await api("/send-crashout", { method: "POST" });
    setText("#grok-output", pretty(result));
  } catch (error) {
    setText("#grok-output", `SAFETY / ERROR:\n${error.message}`);
  }
}

async function generateVoice() {
  const message = $("#voice-input").value;
  setText("#voice-output", "Generating call line and WAV...");

  try {
    const result = await api("/api/phase2/call-line", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
    });
    setText("#voice-output", pretty(result));
    if (result.audio_url) {
      $("#voice-audio").src = `${result.audio_url}?t=${Date.now()}`;
    }
  } catch (error) {
    setText("#voice-output", `ERROR:\n${error.message}`);
  }
}

async function callOutbound() {
  setText("#voice-output", "Posting to /call-crashout...");

  try {
    const result = await api("/call-crashout", { method: "POST" });
    setText("#voice-output", pretty(result));
  } catch (error) {
    setText("#voice-output", `SAFETY / ERROR:\n${error.message}`);
  }
}

async function simulateHangup() {
  const form = new URLSearchParams();
  form.set("CallSid", $("#call-sid").value);
  form.set("CallStatus", $("#call-status").value);
  form.set("CallDuration", $("#call-duration").value);
  setText("#hangup-output", "Posting Twilio-style form body to /call-status...");

  try {
    const result = await api("/call-status", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: form,
    });
    setText("#hangup-output", pretty(result));
  } catch (error) {
    setText("#hangup-output", `ERROR:\n${error.message}`);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  refreshStatus();
  $("#phase1-send").addEventListener("click", askPhase1);
  $("#grok-send").addEventListener("click", generateSmsLine);
  $("#send-outbound").addEventListener("click", sendOutboundSms);
  $("#voice-generate").addEventListener("click", generateVoice);
  $("#call-outbound").addEventListener("click", callOutbound);
  $("#simulate-hangup").addEventListener("click", simulateHangup);

  document.querySelectorAll("[data-fill]").forEach((button) => {
    button.addEventListener("click", () => {
      $("#phase1-input").value = button.dataset.fill;
      askPhase1();
    });
  });

  $("#phase1-input").addEventListener("keydown", (event) => {
    if (event.key === "Enter") askPhase1();
  });
});
