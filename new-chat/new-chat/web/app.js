const state = {
  policies: [],
  filtered: [],
  selectedIndex: 0,
  outputMode: "markdown",
  markdown: "",
  jsonText: "",
};

const samplePolicies = [
  {
    title: "关于组织申报2026年中小企业数字化转型专项资金的通知",
    source: "示例政府网",
    url: "https://example.gov.cn/policy/1.html",
    region: "示例市",
    level: "市级",
    published_at: "2026-05-20",
    deadline: "2026-06-30",
    target_entities: ["中小企业", "小微企业", "专精特新"],
    support_type: ["资金补贴"],
    funding_amount: ["最高不超过50万元补贴"],
    application_materials: ["申请表", "营业执照", "项目计划书", "承诺书"],
    departments: ["市工业和信息化局", "市财政局"],
    summary: "为支持中小企业开展数字化转型，对符合条件的制造业企业给予最高不超过50万元补贴。",
    action_items: [
      "核对企业资质、所属行业、纳税和信用记录是否符合申报条件。",
      "准备申请表、营业执照、项目计划书和承诺书。",
      "在 2026-06-30 前完成申报提交。",
    ],
    confidence: 0.9,
  },
];

const els = {
  fileInput: document.querySelector("#fileInput"),
  loadSample: document.querySelector("#loadSample"),
  exportMd: document.querySelector("#exportMd"),
  runAgent: document.querySelector("#runAgent"),
  runKeywords: document.querySelector("#runKeywords"),
  maxPages: document.querySelector("#maxPages"),
  bingKey: document.querySelector("#bingKey"),
  manualUrls: document.querySelector("#manualUrls"),
  llmProvider: document.querySelector("#llmProvider"),
  llmEndpoint: document.querySelector("#llmEndpoint"),
  llmModel: document.querySelector("#llmModel"),
  llmKey: document.querySelector("#llmKey"),
  runStatus: document.querySelector("#runStatus"),
  diagnostics: document.querySelector("#diagnostics"),
  dropZone: document.querySelector("#dropZone"),
  keyword: document.querySelector("#keyword"),
  region: document.querySelector("#region"),
  support: document.querySelector("#support"),
  list: document.querySelector("#policyList"),
  detail: document.querySelector("#policyDetail"),
  outputText: document.querySelector("#outputText"),
  showMarkdown: document.querySelector("#showMarkdown"),
  showJson: document.querySelector("#showJson"),
  totalCount: document.querySelector("#totalCount"),
  deadlineCount: document.querySelector("#deadlineCount"),
  highConfidenceCount: document.querySelector("#highConfidenceCount"),
  regionCount: document.querySelector("#regionCount"),
};

els.fileInput.addEventListener("change", (event) => {
  const file = event.target.files?.[0];
  if (file) readFile(file);
});

els.loadSample.addEventListener("click", () => {
  setPolicies(samplePolicies, toMarkdown(samplePolicies), JSON.stringify(samplePolicies, null, 2));
  setStatus("success", "Sample data loaded.");
});

els.exportMd.addEventListener("click", () => {
  if (!state.filtered.length) return;
  download("policy_briefing.md", toMarkdown(state.filtered), "text/markdown;charset=utf-8");
});

els.runAgent.addEventListener("click", runAgent);
els.showMarkdown.addEventListener("click", () => setOutputMode("markdown"));
els.showJson.addEventListener("click", () => setOutputMode("json"));
els.llmProvider.addEventListener("change", hydrateLlmProviderDefaults);

for (const eventName of ["dragenter", "dragover"]) {
  els.dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    els.dropZone.classList.add("dragging");
  });
}

for (const eventName of ["dragleave", "drop"]) {
  els.dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    els.dropZone.classList.remove("dragging");
  });
}

els.dropZone.addEventListener("drop", (event) => {
  const file = event.dataTransfer?.files?.[0];
  if (file) readFile(file);
});

for (const input of [els.keyword, els.region, els.support]) {
  input.addEventListener("input", applyFilters);
}

function readFile(file) {
  const reader = new FileReader();
  reader.onload = () => {
    try {
      const policies = JSON.parse(String(reader.result));
      setPolicies(policies, toMarkdown(policies), JSON.stringify(policies, null, 2));
      setStatus("success", "JSON imported.");
    } catch (error) {
      setStatus("error", "Cannot parse JSON. Please use policy-agent output.");
    }
  };
  reader.readAsText(file, "utf-8");
}

async function runAgent() {
  els.runAgent.disabled = true;
  setStatus("running", "Running search, crawl, extraction, and briefing generation...");
  try {
    const response = await fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        keywords: els.runKeywords.value,
        maxPages: Number(els.maxPages.value || 30),
        bingKey: els.bingKey.value,
        manualUrls: els.manualUrls.value,
        llmProvider: els.llmProvider.value,
        llmEndpoint: els.llmEndpoint.value,
        llmModel: els.llmModel.value,
        llmKey: els.llmKey.value,
      }),
    });
    const payload = await response.json();
    if (!payload.ok) throw new Error(payload.error || "Run failed");
    const items = payload.items || [];
    setPolicies(items, payload.markdown || toMarkdown(items), JSON.stringify(payload.json || items, null, 2));
    renderDiagnostics(payload.diagnostics);
    setStatus("success", `Generated ${items.length} policy briefings. Results are also saved in the out folder.`);
  } catch (error) {
    setStatus("error", `Run failed: ${error.message}. Start the site with start_website.bat.`);
  } finally {
    els.runAgent.disabled = false;
  }
}

function setPolicies(policies, markdown, jsonText) {
  state.policies = Array.isArray(policies) ? policies : [];
  state.selectedIndex = 0;
  state.markdown = markdown || toMarkdown(state.policies);
  state.jsonText = jsonText || JSON.stringify(state.policies, null, 2);
  hydrateFilters();
  applyFilters();
  renderOutput();
}

function hydrateFilters() {
  fillSelect(els.region, unique(state.policies.map((item) => item.region).filter(Boolean)), "All regions");
  fillSelect(els.support, unique(state.policies.flatMap((item) => item.support_type || [])), "All support types");
}

function fillSelect(select, values, placeholder) {
  const current = select.value;
  select.innerHTML = `<option value="">${placeholder}</option>`;
  for (const value of values) {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = value;
    select.append(option);
  }
  select.value = values.includes(current) ? current : "";
}

function applyFilters() {
  const keyword = els.keyword.value.trim().toLowerCase();
  const region = els.region.value;
  const support = els.support.value;
  state.filtered = state.policies.filter((item) => {
    const haystack = [
      item.title,
      item.source,
      item.region,
      item.level,
      item.summary,
      ...(item.target_entities || []),
      ...(item.support_type || []),
      ...(item.departments || []),
    ].join(" ").toLowerCase();
    return (
      (!keyword || haystack.includes(keyword)) &&
      (!region || item.region === region) &&
      (!support || (item.support_type || []).includes(support))
    );
  });
  if (state.selectedIndex >= state.filtered.length) state.selectedIndex = 0;
  render();
}

function render() {
  renderStats();
  renderList();
  renderDetail();
}

function renderStats() {
  const regions = unique(state.filtered.map((item) => item.region).filter(Boolean));
  els.totalCount.textContent = state.filtered.length;
  els.deadlineCount.textContent = state.filtered.filter((item) => item.deadline).length;
  els.highConfidenceCount.textContent = state.filtered.filter((item) => Number(item.confidence || 0) >= 0.8).length;
  els.regionCount.textContent = regions.length;
}

function renderList() {
  els.list.innerHTML = "";
  if (!state.filtered.length) {
    els.list.innerHTML = '<div class="empty">No matching policies.</div>';
    return;
  }
  state.filtered.forEach((item, index) => {
    const card = document.createElement("button");
    card.className = `policy-card${index === state.selectedIndex ? " active" : ""}`;
    card.type = "button";
    card.innerHTML = `
      <h2>${escapeHtml(item.title || "Untitled policy")}</h2>
      <div class="meta-row">
        <span class="tag">${escapeHtml(item.region || "Unknown region")}</span>
        <span class="tag">${escapeHtml(item.level || "Unknown level")}</span>
        ${item.deadline ? `<span class="tag warning">Deadline ${escapeHtml(item.deadline)}</span>` : ""}
        <span class="tag accent">Confidence ${formatConfidence(item.confidence)}</span>
      </div>
    `;
    card.addEventListener("click", () => {
      state.selectedIndex = index;
      render();
    });
    els.list.append(card);
  });
}

function renderDetail() {
  const item = state.filtered[state.selectedIndex];
  if (!item) {
    els.detail.innerHTML = '<div class="empty">Run the agent or load data to view policy details.</div>';
    return;
  }
  els.detail.innerHTML = `
    <section class="detail">
      <div class="detail-header">
        <div class="meta-row">
          <span class="tag">${escapeHtml(item.source || "Unknown source")}</span>
          <span class="tag">${escapeHtml(item.region || "Unknown region")}</span>
          <span class="tag accent">Confidence ${formatConfidence(item.confidence)}</span>
        </div>
        <h2>${escapeHtml(item.title || "Untitled policy")}</h2>
        <a class="button" href="${escapeAttr(item.url || "#")}" target="_blank" rel="noreferrer">Open Source</a>
      </div>
      <div class="detail-grid">
        ${field("Level", item.level)}
        ${field("Published", item.published_at)}
        ${field("Deadline", item.deadline || "Not found")}
        ${field("Target entities", joinList(item.target_entities))}
        ${field("Support type", joinList(item.support_type))}
        ${field("Funding", joinList(item.funding_amount))}
        ${field("Materials", joinList(item.application_materials))}
        ${field("Departments", joinList(item.departments))}
        ${field("URL", item.url)}
      </div>
      <div class="detail-section">
        <h3>Summary</h3>
        <p>${escapeHtml(item.summary || "No summary generated.")}</p>
      </div>
      <div class="detail-section">
        <h3>Action Items</h3>
        <ul>${(item.action_items || []).map((text) => `<li>${escapeHtml(text)}</li>`).join("")}</ul>
      </div>
    </section>
  `;
}

function renderOutput() {
  els.outputText.textContent = state.outputMode === "markdown" ? state.markdown : state.jsonText;
}

function setOutputMode(mode) {
  state.outputMode = mode;
  els.showMarkdown.classList.toggle("active", mode === "markdown");
  els.showJson.classList.toggle("active", mode === "json");
  renderOutput();
}

function field(label, value) {
  return `<div class="field"><span>${escapeHtml(label)}</span><p>${escapeHtml(value || "Not found")}</p></div>`;
}

function toMarkdown(items) {
  const lines = ["# Government Support Policy Briefing", ""];
  items.forEach((item, index) => {
    lines.push(`## ${index + 1}. ${item.title || "Untitled policy"}`, "");
    lines.push(`- Source: ${item.source || "Unknown"}`);
    lines.push(`- Region / Level: ${item.region || "Unknown"} / ${item.level || "Unknown"}`);
    lines.push(`- Published: ${item.published_at || "Not found"}`);
    lines.push(`- Deadline: ${item.deadline || "Not found"}`);
    lines.push(`- Target entities: ${joinList(item.target_entities)}`);
    lines.push(`- Support type: ${joinList(item.support_type)}`);
    lines.push(`- Funding: ${joinList(item.funding_amount)}`);
    lines.push(`- Materials: ${joinList(item.application_materials)}`);
    lines.push(`- Departments: ${joinList(item.departments)}`);
    lines.push(`- URL: ${item.url || ""}`, "");
    lines.push(item.summary || "No summary generated.", "");
    if (item.action_items?.length) {
      lines.push("Action items:");
      item.action_items.forEach((action) => lines.push(`- ${action}`));
      lines.push("");
    }
  });
  return lines.join("\n");
}

function setStatus(type, message) {
  els.runStatus.className = `status ${type}`;
  els.runStatus.textContent = message;
}

function renderDiagnostics(diagnostics) {
  if (!diagnostics) {
    els.diagnostics.innerHTML = "";
    return;
  }
  els.diagnostics.innerHTML = `
    <div><strong>${diagnostics.candidates}</strong> candidates discovered</div>
    <div><strong>${diagnostics.crawled_pages}</strong> pages crawled</div>
    <div><strong>${diagnostics.briefs}</strong> policy briefings extracted</div>
    <div>LLM: <strong>${diagnostics.llm_requested ? diagnostics.llm_provider : "not used"}</strong></div>
  `;
}

function hydrateLlmProviderDefaults() {
  if (els.llmProvider.value === "deepseek") {
    els.llmEndpoint.placeholder = "Optional. Defaults to https://api.deepseek.com/chat/completions";
    if (!els.llmModel.value.trim()) els.llmModel.value = "deepseek-chat";
    return;
  }
  if (els.llmProvider.value === "gemini") {
    els.llmEndpoint.placeholder = "Optional for Gemini.";
    return;
  }
  els.llmEndpoint.placeholder = "Required for OpenAI-compatible.";
}

function download(filename, content, type) {
  const blob = new Blob([content], { type });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

function joinList(values) {
  return Array.isArray(values) && values.length ? values.join("、") : "Not found";
}

function unique(values) {
  return [...new Set(values)].sort((a, b) => String(a).localeCompare(String(b), "zh-CN"));
}

function formatConfidence(value) {
  return `${Math.round(Number(value || 0) * 100)}%`;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function escapeAttr(value) {
  return escapeHtml(value).replaceAll("`", "&#096;");
}

render();
renderOutput();
hydrateLlmProviderDefaults();
