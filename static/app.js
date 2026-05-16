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
  let health = null;
  try {
    health = await api("/health");
    setText("#health-counter", `SERVER: ${health.ok ? "ONLINE" : "BAD"}`);
    setText("#twilio-counter", `TWILIO: ${health.twilio_configured ? "READY" : "LOCKED"}`);
    setText("#tts-counter", `TTS: ${health.supertonic_available ? "SUPERTONIC" : "FALLBACK"}`);
    setText("#phone-counter", `PHONE: ${health.test_phone_display || "NOT SET"}`);
    setText("#outbound-counter", `OUTBOUND: ${health.outbound_enabled ? "ARMED" : "LOCKED"}`);
  } catch (error) {
    setText("#health-counter", "SERVER: OFFLINE");
    setText("#twilio-counter", "TWILIO: ????");
    setText("#tts-counter", "TTS: ????");
    setText("#phone-counter", "PHONE: ????");
    setText("#outbound-counter", "OUTBOUND: ????");
  }

  try {
    const csv = await api("/api/csv");
    setText("#csv-counter", `CSV ROWS: ${String(csv.row_count).padStart(4, "0")}`);
    renderCsvRows(csv.sample_rows);
  } catch (error) {
    setText("#csv-counter", "CSV ROWS: FAIL");
  }
}

async function refreshConfig() {
  try {
    const config = await api("/api/config");
    $("#phone-input").value = config.test_phone_number || "";
    setText("#phone-counter", `PHONE: ${config.test_phone_display || "NOT SET"}`);
    setText("#outbound-counter", `OUTBOUND: ${config.outbound_enabled ? "ARMED" : "LOCKED"}`);
    setText("#phone-output", pretty(config));
  } catch (error) {
    setText("#phone-output", `ERROR:\n${error.message}`);
  }
}

async function savePhone() {
  const phoneNumber = $("#phone-input").value;
  setText("#phone-output", "Saving phone number to backend runtime config...");

  try {
    const result = await api("/api/config/phone", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ phone_number: phoneNumber }),
    });
    setText("#phone-output", pretty(result));
    if (result.ok) {
      await refreshStatus();
    }
  } catch (error) {
    setText("#phone-output", `ERROR:\n${error.message}`);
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
    setText("#grok-output", `${result.ok ? "SENT" : "SAFETY LOCK"}\n${pretty(result)}`);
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
    setText("#voice-output", `${result.ok ? "CALL STARTED" : "SAFETY LOCK"}\n${pretty(result)}`);
  } catch (error) {
    setText("#voice-output", `SAFETY / ERROR:\n${error.message}`);
  }
}

async function postVoiceForm(path, form, outputSelector) {
  setText(outputSelector, `Posting Twilio-style form to ${path}...`);
  try {
    const result = await api(path, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: form,
    });
    setText(outputSelector, result);
  } catch (error) {
    setText(outputSelector, `ERROR:\n${error.message}`);
  }
}

async function previewVoiceStart() {
  const form = new URLSearchParams();
  form.set("CallSid", $("#voice-call-sid").value);
  await postVoiceForm("/voice/start", form, "#voice-loop-output");
}

async function previewVoiceTurn() {
  const form = new URLSearchParams();
  form.set("CallSid", $("#voice-call-sid").value);
  form.set("SpeechResult", $("#voice-speech").value);
  form.set("Confidence", $("#voice-confidence").value);
  await postVoiceForm("/voice/turn", form, "#voice-loop-output");
}

async function previewVoiceTimeout() {
  const form = new URLSearchParams();
  form.set("CallSid", $("#voice-call-sid").value);
  await postVoiceForm("/voice/timeout", form, "#voice-loop-output");
}

async function previewVoiceEnd() {
  const form = new URLSearchParams();
  form.set("CallSid", $("#voice-call-sid").value);
  await postVoiceForm("/voice/end", form, "#voice-loop-output");
}

async function previewDemon() {
  $("#voice-input").value = $("#demon-prompt").value;
  await generateVoice();
  setText("#demon-output", $("#voice-output").textContent);
}

async function startDemonMode() {
  const phoneNumber = $("#phone-input").value;
  const prompt = $("#demon-prompt").value;
  setText("#demon-output", "Posting to /api/full-crashout-demon/start...");

  try {
    const result = await api("/api/full-crashout-demon/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ phone_number: phoneNumber, prompt }),
    });
    setText("#demon-output", `${result.ok ? "DEMON CALL STARTED" : "SAFETY LOCK"}\n${pretty(result)}`);
    if (result.ok) {
      await refreshStatus();
    }
  } catch (error) {
    setText("#demon-output", `SAFETY / ERROR:\n${error.message}`);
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
  refreshConfig();
  $("#phase1-send").addEventListener("click", askPhase1);
  $("#save-phone").addEventListener("click", savePhone);
  $("#refresh-config").addEventListener("click", refreshConfig);
  $("#grok-send").addEventListener("click", generateSmsLine);
  $("#send-outbound").addEventListener("click", sendOutboundSms);
  $("#voice-generate").addEventListener("click", generateVoice);
  $("#call-outbound").addEventListener("click", callOutbound);
  $("#voice-start-preview").addEventListener("click", previewVoiceStart);
  $("#voice-turn-preview").addEventListener("click", previewVoiceTurn);
  $("#voice-timeout-preview").addEventListener("click", previewVoiceTimeout);
  $("#voice-end-preview").addEventListener("click", previewVoiceEnd);
  $("#preview-demon").addEventListener("click", previewDemon);
  $("#start-demon").addEventListener("click", startDemonMode);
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
