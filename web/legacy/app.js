/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 * WeChat Relationship AI Dashboard - Core SPA Engine (Vanilla JS)
 */

const state = {
  selectedSessionId: null,
  pkSessionId: null,
  pkPerspective: "joint",
  searchRequestId: 0,
  trendPoints: [],
  trendLabel: "",
  trendHover: null,
  graph: null,
  graphRequestId: 0,
  graphMinSeverity: 75,
  selectedEventId: null,
  agentMessages: [],
  agentRunId: null,
  agentRunning: false,
  agentAbortController: null,
  agentRunRequestId: 0,
  agentStopRequested: false,
  agentWorkspaceItems: [],
  agentWorkspaceContextOpen: new Set(),
  agentConfig: null,
  activeObject: null,
  objects: [],
  objectPollTimer: null,
  pkAttachments: [],
  agentAttachments: [],
  agentAttachmentReadPromise: null,
  pkHistory: [],
  agentRuns: [],
  profile: {
    relationship_type: "romantic",
    relationship_label: "关系分析",
    participant_a_label: "用户 A",
    participant_b_label: "用户 B",
    closeness_metric_label: "甜度",
    support_score_negative_label: "用户 A",
    support_score_positive_label: "用户 B",
    argument_label: "冲突/分歧",
  },
};

const els = {
  status: document.querySelector("#status"),
  homeButton: document.querySelector("#homeButton"),
  sidebarToggle: document.querySelector("#sidebarToggle"),
  navTabs: document.querySelectorAll("[data-page-target]"),
  pages: document.querySelectorAll("[data-page]"),
  systemStatusButton: document.querySelector("#systemStatusButton"),
  systemStatusDialog: document.querySelector("#systemStatusDialog"),
  systemStatusClose: document.querySelector("#systemStatusClose"),
  systemStatusBody: document.querySelector("#systemStatusBody"),
  sessionCount: document.querySelector("#sessionCount"),
  findingCount: document.querySelector("#findingCount"),
  sweetnessAvg: document.querySelector("#sweetnessAvg"),
  coldnessAvg: document.querySelector("#coldnessAvg"),
  metricSelect: document.querySelector("#metricSelect"),
  trendCanvas: document.querySelector("#trendCanvas"),
  trendTooltip: document.querySelector("#trendTooltip"),
  graphMeta: document.querySelector("#graphMeta"),
  graphSeverityFilter: document.querySelector("#graphSeverityFilter"),
  participantATraitBubbles: document.querySelector("#participantATraitBubbles"),
  participantATraitProgress: document.querySelector("#participantATraitProgress"),
  eventBubbles: document.querySelector("#eventBubbles"),
  participantBTraitBubbles: document.querySelector("#participantBTraitBubbles"),
  participantBTraitProgress: document.querySelector("#participantBTraitProgress"),
  eventDetailBody: document.querySelector("#eventDetailBody"),
  searchInput: document.querySelector("#searchInput"),
  searchType: document.querySelector("#searchType"),
  searchButton: document.querySelector("#searchButton"),
  searchResults: document.querySelector("#searchResults"),
  pkWorkspace: document.querySelector(".pk-workspace"),
  pkLayout: document.querySelector(".pk-layout"),
  pkStartScreen: document.querySelector("#pkStartScreen"),
  pkStartButton: document.querySelector("#pkStartButton"),
  pkRoundInput: document.querySelector("#pkRoundInput"),
  pkRoundButton: document.querySelector("#pkRoundButton"),
  pkImageInput: document.querySelector("#pkImageInput"),
  pkAttachmentLabel: document.querySelector("#pkAttachmentLabel"),
  pkPerspectiveButtons: document.querySelectorAll("[data-pk-perspective]"),
  pkLoadSelect: document.querySelector("#pkLoadSelect"),
  pkHistoryToggle: document.querySelector("#pkHistoryToggle"),
  pkHistoryLabel: document.querySelector("#pkHistoryLabel"),
  pkHistoryMenu: document.querySelector("#pkHistoryMenu"),
  pkLoadButton: document.querySelector("#pkLoadButton"),
  pkSupportMarker: document.querySelector("#pkSupportMarker"),
  pkSupportText: document.querySelector("#pkSupportText"),
  pkResult: document.querySelector("#pkResult"),
  agentLayout: document.querySelector(".agent-layout-grid"),
  agentInput: document.querySelector("#agentInput"),
  agentButton: document.querySelector("#agentButton"),
  agentImageInput: document.querySelector("#agentImageInput"),
  agentAttachmentLabel: document.querySelector("#agentAttachmentLabel"),
  agentAttachmentPreview: document.querySelector("#agentAttachmentPreview"),
  imagePreviewDialog: document.querySelector("#imagePreviewDialog"),
  imagePreviewImage: document.querySelector("#imagePreviewImage"),
  imagePreviewClose: document.querySelector("#imagePreviewClose"),
  agentMessages: document.querySelector("#agentMessages"),
  agentResult: document.querySelector("#agentResult"),
  agentRunSelect: document.querySelector("#agentRunSelect"),
  agentHistoryToggle: document.querySelector("#agentHistoryToggle"),
  agentHistoryLabel: document.querySelector("#agentHistoryLabel"),
  agentHistoryMenu: document.querySelector("#agentHistoryMenu"),
  agentLoadButton: document.querySelector("#agentLoadButton"),
  agentNewButton: document.querySelector("#agentNewButton"),
  agentConfigSaveButton: document.querySelector("#agentConfigSaveButton"),
  agentConfigReloadButton: document.querySelector("#agentConfigReloadButton"),
  objectCreateButton: document.querySelector("#objectCreateButton"),
  objectCreateDialog: document.querySelector("#objectCreateDialog"),
  objectCreateClose: document.querySelector("#objectCreateClose"),
  objectCreateForm: document.querySelector("#objectCreateForm"),
  objectRelationshipType: document.querySelector("#objectRelationshipType"),
  objectSelfName: document.querySelector("#objectSelfName"),
  objectOpponentName: document.querySelector("#objectOpponentName"),
  objectChatFile: document.querySelector("#objectChatFile"),
  objectTranscriptFile: document.querySelector("#objectTranscriptFile"),
  objectRedactionRows: document.querySelector("#objectRedactionRows"),
  objectAddRedactionRow: document.querySelector("#objectAddRedactionRow"),
  objectCreateStatus: document.querySelector("#objectCreateStatus"),
  objectCreateSubmit: document.querySelector("#objectCreateSubmit"),
  objectSwitchSelect: document.querySelector("#objectSwitchSelect"),
  objectPipelinePanel: document.querySelector("#objectPipelinePanel"),
  agentUserConfigInput: document.querySelector("#agentUserConfigInput"),
  agentSoulConfigInput: document.querySelector("#agentSoulConfigInput"),
  agentSoulTemplateSelect: document.querySelector("#agentSoulTemplateSelect"),
  agentConfigStatus: document.querySelector("#agentConfigStatus"),
  configTextProvider: document.querySelector("#configTextProvider"),
  configTextModel: document.querySelector("#configTextModel"),
  configTextProviderFields: document.querySelector("#configTextProviderFields"),
  configImageProvider: document.querySelector("#configImageProvider"),
  configImageModel: document.querySelector("#configImageModel"),
  configImageProviderFields: document.querySelector("#configImageProviderFields"),
  configEmbeddingModel: document.querySelector("#configEmbeddingModel"),
  configAllowRawTextContext: document.querySelector("#configAllowRawTextContext"),
  flagFilter: document.querySelector("#flagFilter"),
  sessionOrder: document.querySelector("#sessionOrder"),
  sessionList: document.querySelector("#sessionList"),
  findingFilter: document.querySelector("#findingFilter"),
  severityFilter: document.querySelector("#severityFilter"),
  findingList: document.querySelector("#findingList"),
  detailTitle: document.querySelector("#detailTitle"),
  detailBody: document.querySelector("#detailBody"),
  queryDetailTitle: document.querySelector("#queryDetailTitle"),
  queryDetailBody: document.querySelector("#queryDetailBody"),

  // Custom interactive ocean canvas
  oceanCanvas: document.querySelector("#oceanCanvas"),
  mapOceanCanvas: document.querySelector("#mapOceanCanvas"),
};

function profile() {
  return state.profile || {};
}

function participantALabel() {
  return profile().participant_a_label || "用户 A";
}

function participantBLabel() {
  return profile().participant_b_label || "用户 B";
}

function closenessLabel() {
  return profile().closeness_metric_label || "甜度";
}

function pkSideALabel() {
  return profile().support_score_negative_label || participantALabel();
}

function pkSideBLabel() {
  return profile().support_score_positive_label || participantBLabel();
}

function agentIntroText() {
  return "";
}

function setSidebarCollapsed(collapsed) {
  document.body.classList.toggle("sidebar-collapsed", collapsed);
  els.sidebarToggle?.setAttribute("aria-expanded", String(!collapsed));
  els.sidebarToggle?.setAttribute("title", collapsed ? "展开侧栏" : "收起侧栏");
  els.sidebarToggle?.setAttribute("aria-label", collapsed ? "展开侧栏" : "收起侧栏");
  try {
    localStorage.setItem("wechat-ai-sidebar-collapsed", collapsed ? "1" : "0");
  } catch {
    // Storage is optional in private browser contexts.
  }
}

function restoreSidebarState() {
  try {
    const stored = localStorage.getItem("wechat-ai-sidebar-collapsed");
    if (stored === "0") {
      setSidebarCollapsed(false);
      return;
    }
    if (stored === "1") {
      setSidebarCollapsed(true);
      return;
    }
  } catch {
    // Keep the HTML default.
  }
  setSidebarCollapsed(document.body.classList.contains("sidebar-collapsed"));
}

function metricLabel(metric) {
  const labels = {
    user_a_emotion_score: `${participantALabel()}情绪值`,
    user_b_emotion_score: `${participantBLabel()}情绪值`,
    sweetness_score: closenessLabel(),
    care_score: "关心程度",
    coldness_score: "冷淡指数",
  };
  return labels[metric] || metric;
}

function normalizePerspective(value) {
  if (["male", "man", "user_a", "a", "participant_a"].includes(value)) return "participant_a";
  if (["female", "woman", "user_b", "b", "participant_b"].includes(value)) return "participant_b";
  return "joint";
}

function applyProfileLabels() {
  // Update dropdown texts
  const metricOption = els.metricSelect?.querySelector('option[value="sweetness_score"]');
  if (metricOption) metricOption.textContent = closenessLabel();

  const optionA = els.metricSelect?.querySelector('option[value="user_a_emotion_score"]');
  if (optionA) optionA.textContent = `${participantALabel()}情绪`;

  const optionB = els.metricSelect?.querySelector('option[value="user_b_emotion_score"]');
  if (optionB) optionB.textContent = `${participantBLabel()}情绪`;

  const orderOption = els.sessionOrder?.querySelector('option[value="sweetness_score"]');
  if (orderOption) orderOption.textContent = `按${closenessLabel()}高`;

  // Update static textual placeholders
  document.querySelectorAll("[data-profile-label='closeness']").forEach((node) => {
    node.textContent = closenessLabel();
  });
  document.querySelectorAll("[data-profile-label='participant-a']").forEach((node) => {
    node.textContent = participantALabel();
  });
  document.querySelectorAll("[data-profile-label='participant-b']").forEach((node) => {
    node.textContent = participantBLabel();
  });
  document.querySelectorAll("[data-profile-label='support-negative']").forEach((node) => {
    node.textContent = pkSideALabel();
  });
  document.querySelectorAll("[data-profile-label='support-positive']").forEach((node) => {
    node.textContent = pkSideBLabel();
  });

  // Update view mode POVs
  document.querySelectorAll("[data-pk-perspective='participant_a']").forEach((node) => {
    node.innerHTML = `<span class="dot-icon bg-blue"></span>${escapeHtml(pkSideALabel())} 视角`;
    node.title = `${pkSideALabel()}视角`;
  });
  document.querySelectorAll("[data-pk-perspective='participant_b']").forEach((node) => {
    node.innerHTML = `<span class="dot-icon bg-red"></span>${escapeHtml(pkSideBLabel())} 视角`;
    node.title = `${pkSideBLabel()}视角`;
  });

  document.querySelectorAll("[data-profile-label='agent-intro']").forEach((node) => {
    node.textContent = agentIntroText();
  });
}

async function fetchJson(path) {
  const response = await fetch(path);
  if (!response.ok) {
    throw new Error(await responseErrorMessage(response));
  }
  return response.json();
}

async function postJson(path, payload, options = {}) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal: options.signal,
  });
  if (!response.ok) {
    throw new Error(await responseErrorMessage(response));
  }
  return response.json();
}

async function deleteJson(path) {
  const response = await fetch(path, { method: "DELETE" });
  if (!response.ok) {
    throw new Error(await responseErrorMessage(response));
  }
  return response.json();
}

async function responseErrorMessage(response) {
  try {
    const payload = await response.clone().json();
    if (payload?.detail) return String(payload.detail);
  } catch {
    // Fall through.
  }
  try {
    const text = await response.text();
    if (text) return `${response.status} ${response.statusText}: ${text.slice(0, 240)}`;
  } catch {
    // Fall through.
  }
  return `${response.status} ${response.statusText}`;
}

function setStatus(text, isError = false) {
  if (!els.status) return;
  els.status.textContent = text;
  els.status.classList.toggle("error", isError);
}

function isComposingInput(event) {
  return Boolean(event.isComposing || event.key === "Process" || event.keyCode === 229);
}

function isAbortError(error) {
  return error?.name === "AbortError" || String(error?.message || "").toLowerCase().includes("abort");
}

function fmt(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "--";
  return Number(value).toFixed(1).replace(/\.0$/, "");
}

function nextAttachmentId() {
  return `att_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
}

function attachmentName(file, index = 0, fallbackPrefix = "Image", generatedName = false) {
  return generatedName ? `[${fallbackPrefix} #${index + 1}]` : file?.name || `${fallbackPrefix} #${index + 1}`;
}

function attachmentSummaries(files, { fallbackPrefix = "Image", generatedName = false } = {}) {
  return Array.from(files || []).map((file, index) => ({
    id: nextAttachmentId(),
    name: attachmentName(file, index, fallbackPrefix, generatedName),
    type: file.type || "application/octet-stream",
    size: file.size,
  }));
}

function fileToDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.addEventListener("load", () => resolve(String(reader.result || "")));
    reader.addEventListener("error", () => reject(reader.error || new Error("图片读取失败")));
    reader.readAsDataURL(file);
  });
}

async function imageAttachmentPayloads(files, maxCount = 4, maxBytes = 6 * 1024 * 1024, { fallbackPrefix = "Image", generatedName = false } = {}) {
  const selected = Array.from(files || []).filter((file) => file.type.startsWith("image/")).slice(0, maxCount);
  const payloads = [];
  for (const [index, file] of selected.entries()) {
    const item = {
      id: nextAttachmentId(),
      name: attachmentName(file, index, fallbackPrefix, generatedName),
      type: file.type || "image/*",
      size: file.size,
    };
    if (file.size <= maxBytes) {
      item.data_url = await fileToDataUrl(file);
    } else {
      item.error = "图片超过 6MB，未发送原图内容";
    }
    payloads.push(item);
  }
  return payloads;
}

function attachmentLabel(attachments) {
  if (!attachments?.length) return "";
  if (attachments.length === 1) return attachments[0].name;
  return `${attachments.length} 张图片`;
}

function updateAttachmentLabel(labelEl, attachments) {
  if (!labelEl) return;
  labelEl.textContent = attachmentLabel(attachments);
}

function renderAttachmentPreview(previewEl, attachments) {
  if (!previewEl) return;
  const items = attachments || [];
  previewEl.classList.toggle("has-items", Boolean(items.length));
  previewEl.innerHTML = items.map((item, index) => {
    const name = item.name || `Image #${index + 1}`;
    const image = item.data_url ? `<img src="${escapeHtml(item.data_url)}" alt="${escapeHtml(name)}" />` : "";
    return `
      <div class="attachment-preview-card" data-attachment-id="${escapeHtml(item.id || String(index))}" data-preview-attachment="${escapeHtml(item.id || String(index))}" title="点击预览图片">
        ${image}
        <span title="${escapeHtml(name)}">${escapeHtml(name)}</span>
        <button type="button" data-remove-attachment="${escapeHtml(item.id || String(index))}" title="移除图片" aria-label="移除图片">×</button>
      </div>
    `;
  }).join("");
}

function attachmentDisplayPayloads(attachments) {
  return (attachments || []).map((item) => ({
    name: item.name,
    type: item.type,
    size: item.size,
    error: item.error,
    readable: Boolean(item.data_url),
  }));
}

function clearAttachments(kind) {
  if (kind === "pk") {
    state.pkAttachments = [];
    if (els.pkImageInput) els.pkImageInput.value = "";
    updateAttachmentLabel(els.pkAttachmentLabel, state.pkAttachments);
    return;
  }
  state.agentAttachments = [];
  state.agentAttachmentReadPromise = null;
  if (els.agentImageInput) els.agentImageInput.value = "";
  updateAttachmentLabel(els.agentAttachmentLabel, state.agentAttachments);
  renderAttachmentPreview(els.agentAttachmentPreview, state.agentAttachments);
}

function updateAgentAttachmentUi() {
  updateAttachmentLabel(els.agentAttachmentLabel, state.agentAttachments);
  renderAttachmentPreview(els.agentAttachmentPreview, state.agentAttachments);
}

function removeAgentAttachment(attachmentId) {
  state.agentAttachments = (state.agentAttachments || []).filter((item, index) => {
    const id = item.id || String(index);
    return id !== attachmentId;
  });
  if (els.agentImageInput) els.agentImageInput.value = "";
  updateAgentAttachmentUi();
}

async function addAgentImageAttachments(files, { append = true, fallbackPrefix = "Image", generatedName = false } = {}) {
  const sourceFiles = Array.from(files || []).filter((file) => file.type.startsWith("image/"));
  if (!sourceFiles.length) return;
  const existing = append ? state.agentAttachments || [] : [];
  const remainingSlots = Math.max(0, 4 - existing.length);
  if (!remainingSlots) return;
  const selected = sourceFiles.slice(0, remainingSlots);
  const pending = attachmentSummaries(selected, { fallbackPrefix, generatedName });
  state.agentAttachments = [...existing, ...pending];
  updateAgentAttachmentUi();
  state.agentAttachmentReadPromise = imageAttachmentPayloads(selected, remainingSlots, undefined, { fallbackPrefix, generatedName });
  try {
    const payloads = await state.agentAttachmentReadPromise;
    const pendingIds = new Set(pending.map((item) => item.id));
    const activePendingIds = new Set(
      (state.agentAttachments || [])
        .filter((item) => pendingIds.has(item.id))
        .map((item) => item.id),
    );
    const retained = (state.agentAttachments || []).filter((item) => !pendingIds.has(item.id));
    const resolved = payloads
      .map((item, index) => ({
        ...item,
        id: pending[index]?.id || item.id,
        name: pending[index]?.name || item.name,
      }))
      .filter((item) => activePendingIds.has(item.id));
    state.agentAttachments = [...retained, ...resolved];
    updateAgentAttachmentUi();
  } catch (error) {
    state.agentAttachments = existing;
    updateAgentAttachmentUi();
    renderAgentPendingWorkspace(`<div class="empty text-neon-red">图片读取失败：${escapeHtml(error.message)}</div>`, "图片读取失败");
  } finally {
    state.agentAttachmentReadPromise = null;
  }
}

function imageFilesFromClipboard(event) {
  return Array.from(event.clipboardData?.items || [])
    .filter((item) => item.kind === "file" && item.type.startsWith("image/"))
    .map((item) => item.getAsFile())
    .filter(Boolean);
}

function openImagePreview(attachmentId) {
  const attachment = (state.agentAttachments || []).find((item, index) => {
    const id = item.id || String(index);
    return id === attachmentId;
  });
  if (!attachment?.data_url || !els.imagePreviewDialog || !els.imagePreviewImage) return;
  els.imagePreviewImage.src = attachment.data_url;
  els.imagePreviewImage.alt = attachment.name || "图片预览";
  els.imagePreviewDialog.showModal();
}

function closeImagePreview() {
  if (!els.imagePreviewDialog) return;
  els.imagePreviewDialog.close();
  if (els.imagePreviewImage) {
    els.imagePreviewImage.removeAttribute("src");
  }
}

function formatDateTime(value) {
  if (!value) return "--";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  const dateText = date.toLocaleDateString("zh-CN", { month: "2-digit", day: "2-digit" });
  const timeText = date.toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit", hour12: false });
  return `${dateText} ${timeText}`;
}

function shortDateParts(value) {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return {
    date: date.toLocaleDateString("zh-CN", { month: "2-digit", day: "2-digit" }),
    time: date.toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit", hour12: false }),
  };
}

function formatDateRangeNoYear(startValue, endValue) {
  const start = shortDateParts(startValue);
  const end = shortDateParts(endValue);
  if (!start) return "--";
  if (!end || startValue === endValue) return `${start.date} ${start.time}`;
  if (start.date === end.date) return `${start.date} ${start.time}-${end.time}`;
  return `${start.date} ${start.time} - ${end.date} ${end.time}`;
}

function formatDate(value) {
  if (!value) return "--";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value).slice(0, 10);
  return date.toLocaleDateString("zh-CN", { year: "numeric", month: "2-digit", day: "2-digit" });
}

function formatAxisDate(timestampSeconds) {
  const date = new Date(Number(timestampSeconds) * 1000);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleDateString("zh-CN", { month: "2-digit", day: "2-digit" });
}

function chip(label, hot = false) {
  return `<span class="chip${hot ? " hot" : ""}">${escapeHtml(label)}</span>`;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function renderMarkdown(value) {
  const text = String(value || "").replace(/\r\n/g, "\n").trim();
  if (!text) return "";
  const lines = text.split("\n");
  const blocks = [];
  let paragraph = [];
  let list = [];
  let table = [];
  let code = [];
  let inCode = false;
  const tableSeparatorPattern = /^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$/;
  const parseTableCells = (line) => line.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((cell) => cell.trim());
  const isTableLine = (line) => line.includes("|") && parseTableCells(line).length > 1;
  const flushParagraph = () => {
    if (!paragraph.length) return;
    blocks.push(`<p>${inlineMarkdown(paragraph.join("\n"))}</p>`);
    paragraph = [];
  };
  const flushList = () => {
    if (!list.length) return;
    blocks.push(`<ul>${list.map((item) => `<li>${inlineMarkdown(item)}</li>`).join("")}</ul>`);
    list = [];
  };
  const flushCode = () => {
    blocks.push(`<pre><code>${escapeHtml(code.join("\n"))}</code></pre>`);
    code = [];
  };
  const flushTable = () => {
    if (!table.length) return;
    if (table.length < 2 || !tableSeparatorPattern.test(table[1])) {
      paragraph.push(...table);
      table = [];
      return;
    }
    const header = parseTableCells(table[0]);
    const rows = table.slice(2).filter(isTableLine).map(parseTableCells);
    blocks.push(`
      <div class="markdown-table-wrap">
        <table>
          <thead><tr>${header.map((cell) => `<th>${inlineMarkdown(cell)}</th>`).join("")}</tr></thead>
          <tbody>
            ${rows.map((row) => `<tr>${header.map((_, index) => `<td>${inlineMarkdown(row[index] || "")}</td>`).join("")}</tr>`).join("")}
          </tbody>
        </table>
      </div>
    `);
    table = [];
  };
  for (const line of lines) {
    if (line.trim().startsWith("```")) {
      if (inCode) {
        flushCode();
        inCode = false;
      } else {
        flushTable();
        flushParagraph();
        flushList();
        inCode = true;
      }
      continue;
    }
    if (inCode) {
      code.push(line);
      continue;
    }
    if (!line.trim()) {
      flushTable();
      flushParagraph();
      flushList();
      continue;
    }
    const heading = line.match(/^(#{1,3})\s+(.+)$/);
    if (heading) {
      flushTable();
      flushParagraph();
      flushList();
      const level = Math.min(3, heading[1].length + 2);
      blocks.push(`<h${level}>${inlineMarkdown(heading[2])}</h${level}>`);
      continue;
    }
    const listItem = line.match(/^\s*[-*]\s+(.+)$/);
    if (listItem) {
      flushTable();
      flushParagraph();
      list.push(listItem[1]);
      continue;
    }
    if (isTableLine(line)) {
      flushParagraph();
      flushList();
      table.push(line);
      continue;
    }
    flushTable();
    paragraph.push(line);
  }
  if (inCode) flushCode();
  flushTable();
  flushParagraph();
  flushList();
  return blocks.join("");
}

function inlineMarkdown(value) {
  return escapeHtml(value)
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
    .replace(/\n/g, "<br>");
}

function scorebar(label, value, cold = false) {
  const safeValue = Math.max(0, Math.min(100, Number(value) || 0));
  return `
    <div class="scorebar" title="${label}: ${fmt(safeValue)}%">
      <span>${label}</span>
      <div class="track"><div class="fill${cold ? " cold" : ""}" style="--value: ${safeValue}%"></div></div>
      <strong>${fmt(safeValue)}</strong>
    </div>
  `;
}

function showPage(pageName) {
  els.pages.forEach((page) => {
    page.classList.toggle("active", page.dataset.page === pageName);
  });
  els.navTabs.forEach((tab) => {
    tab.classList.toggle("active", tab.dataset.pageTarget === pageName);
  });
  if (pageName === "overview") {
    loadTrend().catch(() => {});
  }
  if (pageName === "config") {
    loadAgentConfig().catch((error) => setConfigStatus(`配置载入失败：${error.message}`, true));
    loadObjectWorkspace().catch((error) => renderObjectPipelineError(error.message));
    loadPkSessions().catch(() => {});
    loadAgentRuns().catch(() => {});
  }
  if (pageName === "map") {
    loadTraitEventGraph().catch(() => {});
    // Container now has real dimensions; let the local sea canvas re-measure.
    requestAnimationFrame(() => window.dispatchEvent(new Event("map-ocean:resize")));
  }
}

async function loadSummary() {
  const summary = await fetchJson("/api/summary");
  if (summary.relationship_profile) {
    state.profile = summary.relationship_profile;
    applyProfileLabels();
  }
  els.sessionCount.textContent = summary.session_count ?? "--";
  els.findingCount.textContent = summary.lowfreq_findings_count ?? "--";
  if (summary.merged_lowfreq_events_count !== undefined) {
    els.findingCount.textContent = summary.merged_lowfreq_events_count;
  }
  els.sweetnessAvg.textContent = fmt(summary.average_scores?.sweetness_score);
  els.coldnessAvg.textContent = fmt(summary.average_scores?.coldness_score);

  populateSelect(els.flagFilter, summary.flag_counts || {}, "全部 Flags");
  populateSelect(els.findingFilter, summary.finding_counts || {}, "全部行为类型");
}

function populateSelect(select, counts, emptyLabel) {
  const current = select.value;
  select.innerHTML = `<option value="">${emptyLabel}</option>`;
  Object.entries(counts)
    .sort((a, b) => b[1] - a[1])
    .forEach(([key, count]) => {
      const option = document.createElement("option");
      option.value = key;
      option.textContent = `${key} (${count})`;
      select.appendChild(option);
    });
  select.value = current;
}

async function loadSessions() {
  const params = new URLSearchParams({
    limit: "1000",
    order_by: els.sessionOrder.value,
    descending: els.sessionOrder.value === "time" ? "false" : "true",
  });
  if (els.flagFilter.value) params.set("flag", els.flagFilter.value);
  const payload = await fetchJson(`/api/sessions?${params.toString()}`);
  if (!payload.sessions.length) {
    els.sessionList.innerHTML = `<div class="empty">没有匹配的 session 记录</div>`;
    return;
  }
  els.sessionList.innerHTML = payload.sessions.map(renderSessionRow).join("");
  els.sessionList.querySelectorAll("[data-session-id]").forEach((row) => {
    row.addEventListener("click", () => loadSessionDetail(row.dataset.sessionId));
  });
}

function renderSessionRow(session) {
  const flags = (session.flags || []).map((flag) => chip(flag, ["conflict", "cold", "risk", "anomaly"].includes(flag))).join("");
  const sessionTime = formatDateRangeNoYear(session.start_time, session.end_time);
  return `
    <article class="row" data-session-id="${session.session_id}">
      <div class="row-id">${escapeHtml(sessionTime)}<br /><small class="font-mono">#${session.session_id}</small></div>
      <div class="row-main">
        <div class="row-title">
          <span>${escapeHtml(session.vibe || "常规交流")}</span>
          <span style="font-size: 0.75rem; color:var(--text-muted);">${fmt(session.message_count)} 条</span>
        </div>
        ${scorebar(closenessLabel(), session.sweetness_score)}
        ${scorebar("关心", session.care_score)}
        ${scorebar("冷淡", session.coldness_score, true)}
        <div class="chips">${flags || chip("正常互动")}</div>
      </div>
    </article>
  `;
}

async function loadFindings() {
  const params = new URLSearchParams({
    limit: "500",
    min_severity: els.severityFilter.value || "0",
  });
  if (els.findingFilter.value) params.set("finding_type", els.findingFilter.value);
  const payload = await fetchJson(`/api/findings?${params.toString()}`);
  if (!payload.findings.length) {
    els.findingList.innerHTML = `<div class="empty">没有大于此严重程度的行为发现</div>`;
    return;
  }
  els.findingList.innerHTML = payload.findings.map(renderFindingRow).join("");
  els.findingList.querySelectorAll("[data-session-id]").forEach((row) => {
    row.addEventListener("click", () => loadSessionDetail(row.dataset.sessionId));
  });
}

function renderFindingRow(finding) {
  const sessionText = finding.start_session_id && finding.end_session_id && finding.start_session_id !== finding.end_session_id
    ? `#${finding.start_session_id}-${finding.end_session_id}`
    : `#${finding.session_id || finding.start_session_id}`;
  const timeText = formatDateRangeNoYear(finding.start_time, finding.end_time);
  return `
    <article class="row" data-session-id="${finding.session_id || finding.start_session_id}">
      <div class="row-id">${escapeHtml(timeText)}<br /><small class="font-mono" style="color:var(--neon-yellow)">${escapeHtml(sessionText)} · ${fmt(finding.severity)}</small></div>
      <div class="row-main">
        <div class="row-title">
          <span>${escapeHtml(finding.title)}</span>
          <span class="badge" style="font-size: 0.7rem; color: var(--neon-red); background: rgba(218,93,89,0.08); padding:0 4px; border-radius:3px;">严重度 ${fmt(finding.severity)}</span>
        </div>
        <div class="row-text">${escapeHtml(finding.summary)}</div>
        <div class="chips">
          ${chip(finding.finding_type, ["conflict", "cold", "risk", "critical"].includes(finding.finding_type))}
          ${chip(finding.resolution_state || "未评估")}
        </div>
      </div>
    </article>
  `;
}

async function loadSessionDetail(sessionId) {
  state.selectedSessionId = Number(sessionId);
  // Ensure we transition UI view seamlessly
  const panel = document.querySelector(".detail-panel");
  if (panel) {
    panel.scrollIntoView({ behavior: "smooth" });
  }
  els.detailTitle.textContent = `载入会话 #${sessionId} 分布特征中...`;
  const payload = await fetchJson(`/api/sessions/${sessionId}`);
  renderSessionDetail(payload, els.detailTitle, els.detailBody);
}

async function loadQuerySessionDetail(sessionId) {
  state.selectedSessionId = Number(sessionId);
  const panel = document.querySelector(".detail-panel");
  if (panel) {
    panel.scrollIntoView({ behavior: "smooth" });
  }
  els.queryDetailTitle.textContent = `载入检索会话 #${sessionId} 数据中...`;
  const payload = await fetchJson(`/api/sessions/${sessionId}`);
  renderSessionDetail(payload, els.queryDetailTitle, els.queryDetailBody);
}

function renderSessionDetail(payload, titleEl, bodyEl) {
  const session = payload.session;
  const findings = payload.lowfreq_events || payload.lowfreq_findings || [];
  const messages = payload.messages || [];
  const messageWarning = payload.message_session?.warning;
  titleEl.innerHTML = `Session #${session.session_id} <span style="font-family:var(--font-sans);font-weight:normal;opacity:0.6;">(${formatDateTime(session.start_time)} ~ ${formatDateTime(session.end_time)})</span>`;

  bodyEl.innerHTML = `
    <div class="detail-grid">
      ${detailScore(`${participantALabel()}情绪值`, session.user_a_emotion_score)}
      ${detailScore(`${participantBLabel()}情绪值`, session.user_b_emotion_score)}
      ${detailScore(closenessLabel(), session.sweetness_score)}
      ${detailScore("双向感应关心", session.care_score)}
      ${detailScore("冷淡与隔阂度", session.coldness_score)}
    </div>
    <div style="margin: 1.25rem 0; padding:1rem; background:rgba(4,9,16,0.3); border-radius:8px; border:1px solid var(--glass-border-light);">
      <h3 style="font-size:0.85rem; color:#fff; margin-bottom:4px;">情感氛围总结 (Vibe)</h3>
      <p class="row-text" style="color:#fff; font-size:0.88rem;">${escapeHtml(session.vibe || "氛围和平未见异常特征")}</p>
      <div class="chips" style="margin-top:8px;">${(session.flags || []).map((flag) => chip(flag, ["conflict", "cold"].includes(flag))).join("") || chip("正常无标签")}</div>
    </div>

    <h2 class="detail-heading">会话发现之低频事件</h2>
    ${
      findings.length
        ? findings.map((finding) => `
          <div style="padding:0.75rem; background:rgba(250,209,85,0.03); border-left:2px solid var(--neon-yellow); border-radius:4px; margin-bottom:0.5rem;">
            <p class="row-text" style="color:#fff;"><strong>${escapeHtml(finding.title)}</strong> (Severity: ${fmt(finding.severity)})</p>
            <p class="row-text" style="font-size:0.78rem;">${escapeHtml(finding.summary)}</p>
          </div>
        `).join("")
        : `<p class="row-text" style="padding:0.5rem 0;">该短周期会话批次未触发低频特征异常阈值。</p>`
    }

    <h2 class="detail-heading">脱敏对话证据链</h2>
    ${
      messageWarning
        ? `<p class="row-text" style="color:var(--neon-yellow);padding:0.5rem 0;">${escapeHtml(messageWarning)}</p>`
        : ""
    }
    ${renderMessageList(messages)}
  `;
}

function detailScore(label, value) {
  return `
    <div class="detail-score">
      <span>${label}</span>
      <strong>${fmt(value)}</strong>
    </div>
  `;
}

async function loadTrend() {
  const metric = els.metricSelect.value;
  const payload = await fetchJson(`/api/metrics/timeseries?metric=${metric}&bucket=day`);
  state.trendPoints = payload.points || [];
  state.trendLabel = metricLabel(metric);
  state.trendHover = null;
  drawTrend();
}

async function loadTraitEventGraph() {
  if (state.graph) {
    renderTraitEventGraph();
  }
  const requestId = state.graphRequestId + 1;
  state.graphRequestId = requestId;
  const minSeverity = Math.max(0, Math.min(100, Number(els.graphSeverityFilter?.value || 0)));
  const payload = await fetchJson(`/api/trait-event-graph?min_severity=${encodeURIComponent(minSeverity)}`);
  if (requestId !== state.graphRequestId) return;
  state.graph = payload;
  state.graphMinSeverity = minSeverity;
  if (!(payload.events || []).some((event) => event.event_id === state.selectedEventId)) {
    state.selectedEventId = null;
    if (els.eventDetailBody) {
      els.eventDetailBody.innerHTML = `<div class="empty">当前阈值下没有选中的碰撞事件。</div>`;
    }
  }
  if (payload.relationship_profile) {
    state.profile = payload.relationship_profile;
    applyProfileLabels();
  }
  renderTraitEventGraph();
}

async function runSearch() {
  const query = els.searchInput.value.trim();
  if (!query) {
    els.searchResults.innerHTML = `<div class="empty">请输入搜索词，例如“冷战”或“真诚认错”</div>`;
    return;
  }
  const requestId = state.searchRequestId + 1;
  state.searchRequestId = requestId;
  els.searchButton.disabled = true;
  els.searchResults.innerHTML = `
    <div class="empty">
      <div class="empty-icon-waves"></div>
      <p>AI 正在通过本地索引计算语义距离...</p>
    </div>
  `;
  const params = new URLSearchParams({ query, limit: "50" });
  if (els.searchType.value) params.set("chunk_type", els.searchType.value);
  try {
    const payload = await fetchJson(`/api/vector-rag/query?${params.toString()}`);
    if (requestId !== state.searchRequestId) return;
    const evidence = payload.results || [];
    if (!evidence.length) {
      els.searchResults.innerHTML = `<div class="empty">未检索到与“${escapeHtml(query)}”高相关联的会话文本</div>`;
      return;
    }
    els.searchResults.innerHTML = `
      ${renderVectorQuerySummary(payload)}
      ${evidence.map(renderSearchResult).join("")}
    `;
    els.searchResults.querySelectorAll("[data-session-id]").forEach((row) => {
      const sessionId = Number(row.dataset.sessionId);
      if (Number.isFinite(sessionId) && sessionId > 0) {
        row.addEventListener("click", () => loadQuerySessionDetail(sessionId));
      }
    });
  } catch (error) {
    els.searchResults.innerHTML = `<div class="empty">检索失败：${escapeHtml(error.message)}</div>`;
  } finally {
    if (requestId === state.searchRequestId) {
      els.searchButton.disabled = false;
    }
  }
}

function renderVectorQuerySummary(payload) {
  return `
    <div class="query-summary">
      <div class="row-title">检索诊断概要</div>
      <div class="chips">
        ${chip(`语义片段 ${(payload.results || []).length} 处`)}
        ${chip(`精准关联会话 ${payload.meta?.exact_match_count ?? 0} 个`)}
        ${chip(`向量引擎: ${payload.meta?.embedding_model || "LAN embedding.v1"}`)}
      </div>
      <div class="row-text">分析意图: ${escapeHtml(payload.query || "")}</div>
    </div>
  `;
}

function searchTypeLabel(result) {
  const type = result.chunk_type || result.doc_type || "";
  const hitCount = result.metadata?.hit_count;
  if (type === "message_window") return hitCount ? `聊天记录片段 · ${hitCount} 条命中` : "聊天记录片段";
  if (type === "session_analysis") return result.session_id ? `会话分析 #${result.session_id}` : "会话分析";
  if (type === "finding") return "事件发现";
  return "证据片段";
}

function cleanSearchPreview(value) {
  return String(value || "")
    .replaceAll("\\n", "\n")
    .split("\n")
    .map((line) => line.replace(/^\[[^\]]+\]\s*/, "").trim())
    .filter((line) => line && !/^time:\s/i.test(line))
    .slice(0, 6)
    .join("\n");
}

function renderSearchPreview(value) {
  const preview = cleanSearchPreview(value);
  return escapeHtml(preview || "没有可预览的聊天片段").replaceAll("\n", "<br />");
}

function renderSearchResult(result) {
  const meta = result.metadata || {};
  const labels = [
    result.chunk_type === "message_window" ? null : (result.doc_type || result.chunk_type),
    meta.finding_type,
    ...(meta.flags || []),
  ].filter(Boolean).slice(0, 3);
  const scoreText = Number.isFinite(Number(result.score)) ? Number(result.score).toFixed(3) : "1.000";
  return `
    <article class="search-card${result.session_id === null || result.session_id === undefined ? " no-link" : ""}" ${result.session_id === null || result.session_id === undefined ? "" : `data-session-id="${result.session_id}"`}>
      <div class="search-card-head">
        <div>
          <strong>${escapeHtml(searchTypeLabel(result))}</strong>
        </div>
        <span class="text-neon-blue">相关度 ${scoreText}</span>
      </div>
      <div class="search-card-text">${renderSearchPreview(result.text || result.snippet || "")}</div>
      <div class="chips">${labels.map((label) => chip(label)).join("")}</div>
    </article>
  `;
}

function renderMessageList(messages) {
  if (!messages.length) {
    return `<p class="row-text" style="color:var(--text-muted)">无对话还原证据。</p>`;
  }
  return `
    <div class="message-list">
      ${messages.map(renderMessage).join("")}
    </div>
  `;
}

function splitMessageQuote(text) {
  const value = String(text || "");
  const normalizeBody = (body) => String(body || "").replace(/\s{2,}/gu, " ").trim();
  const markerIndex = value.indexOf("[引用");
  if (markerIndex < 0) {
    return { body: normalizeBody(value), quote: "" };
  }

  let depth = 1;
  let markerClose = -1;
  for (let index = markerIndex + 1; index < value.length; index += 1) {
    const char = value[index];
    if (char === "[") {
      depth += 1;
    } else if (char === "]") {
      depth -= 1;
      if (depth === 0) {
        markerClose = index;
        break;
      }
    }
  }

  if (markerClose < 0) {
    return { body: value.trim(), quote: "" };
  }

  const markerInner = value.slice(markerIndex + 1, markerClose).trim();
  const quoteMatch = markerInner.match(/^引用(?:\s*[:：]\s*)?([\s\S]+)$/u);
  if (quoteMatch) {
    const quote = String(quoteMatch[1] || "").trim();
    const body = normalizeBody(`${value.slice(0, markerIndex)}${value.slice(markerClose + 1)}`);
    return quote ? { body, quote } : { body: normalizeBody(value), quote: "" };
  }

  if (/^引用$/u.test(markerInner)) {
    const body = normalizeBody(value.slice(0, markerIndex));
    const quote = value.slice(markerClose + 1).trim();
    return quote ? { body, quote } : { body: normalizeBody(value), quote: "" };
  }

  return { body: normalizeBody(value), quote: "" };
}

function mediaSource(message) {
  return message.media_url || message.image_url || message.audio_url || message.file_url || message.thumb_url || "";
}

function formatVoiceTime(seconds) {
  const value = Number(seconds);
  if (!Number.isFinite(value) || value <= 0) return "0:00";
  const rounded = Math.floor(value);
  const minutes = Math.floor(rounded / 60);
  const rest = String(rounded % 60).padStart(2, "0");
  return `${minutes}:${rest}`;
}

function voiceWaveBars(count = 18) {
  return Array.from({ length: count }, (_, index) => {
    const height = 8 + ((index * 7) % 18);
    return `<i style="--bar-height:${height}px"></i>`;
  }).join("");
}

function syncVoicePlayer(player) {
  const audio = player?.querySelector(".voice-audio");
  if (!audio) return;
  const duration = Number.isFinite(audio.duration) && audio.duration > 0
    ? audio.duration
    : Number(player.dataset.duration || 0);
  const current = Number.isFinite(audio.currentTime) ? audio.currentTime : 0;
  const progress = duration > 0 ? Math.max(0, Math.min(100, (current / duration) * 100)) : 0;
  player.style.setProperty("--voice-progress", `${progress}%`);
  player.classList.toggle("is-playing", !audio.paused && !audio.ended);
  const elapsed = player.querySelector("[data-voice-elapsed]");
  const total = player.querySelector("[data-voice-total]");
  if (elapsed) elapsed.textContent = formatVoiceTime(current);
  if (total) total.textContent = formatVoiceTime(duration);
}

function pauseOtherVoicePlayers(activeAudio) {
  document.querySelectorAll(".voice-audio").forEach((audio) => {
    if (audio !== activeAudio && !audio.paused) {
      audio.pause();
    }
  });
}

function toggleVoicePlayer(button) {
  const player = button.closest("[data-voice-player]");
  const audio = player?.querySelector(".voice-audio");
  if (!player || !audio) return;
  if (audio.paused || audio.ended) {
    pauseOtherVoicePlayers(audio);
    audio.play().catch(() => {
      player.classList.add("is-error");
    });
  } else {
    audio.pause();
  }
  syncVoicePlayer(player);
}

function seekVoicePlayer(target, event) {
  const player = target.closest("[data-voice-player]");
  const audio = player?.querySelector(".voice-audio");
  if (!player || !audio || !Number.isFinite(audio.duration) || audio.duration <= 0) return;
  const rect = target.getBoundingClientRect();
  const ratio = Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width));
  audio.currentTime = ratio * audio.duration;
  syncVoicePlayer(player);
}

function toggleVoiceTranscript(button) {
  const player = button.closest("[data-voice-player]");
  const transcript = player?.querySelector("[data-voice-transcript]");
  if (!player || !transcript) return;
  const nextExpanded = button.getAttribute("aria-expanded") !== "true";
  button.setAttribute("aria-expanded", String(nextExpanded));
  button.textContent = nextExpanded ? "收起" : "转文字";
  transcript.hidden = !nextExpanded;
  player.classList.toggle("is-transcript-open", nextExpanded);
}

function isMediaLocatorText(text) {
  const value = String(text || "").trim();
  if (!value) return false;
  if (/^https?:\/\//iu.test(value)) return true;
  if (/[\\/]/u.test(value)) return true;
  if (/\.(amr|silk|mp3|wav|m4a|ogg|aac|jpg|jpeg|png|gif|webp|bmp|heic|mp4|mov|m4v|webm)$/iu.test(value)) return true;
  if (/^[0-9a-f]{24,}$/iu.test(value)) return true;
  return false;
}

function isPlaceholderMediaText(text, kind) {
  const value = String(text || "").trim();
  if (!value) return true;
  if (isMediaLocatorText(value)) return true;
  if (kind === "image") return value === "[图片]";
  if (kind === "emoji") return value === "[表情包]" || value === "[表情]";
  if (kind === "voice") return value === "[语音]";
  if (kind === "video") return value === "[视频]";
  if (kind === "file") return value === "[文件]";
  return false;
}

function renderMessageMedia(message, bodyText) {
  const kind = String(message.kind || "");
  const src = mediaSource(message);
  const label = message.media_name || message.source_type || message.kind || "";
  if (kind === "image" || kind === "emoji") {
    if (src) {
      return `
        <figure class="message-media message-image">
          <img src="${escapeHtml(src)}" alt="${escapeHtml(label || (kind === "emoji" ? "表情消息" : "图片消息"))}" loading="lazy" />
        </figure>
      `;
    }
    return `
      <div class="message-media message-media-placeholder">
        <span>${kind === "emoji" ? "表情" : "图片"}</span>
        <strong>${kind === "emoji" ? "暂无可预览表情" : "暂无可预览原图"}</strong>
      </div>
    `;
  }
  if (kind === "voice") {
    const duration = Number(message.duration_ms || 0);
    const durationSeconds = duration > 1000 ? Math.round(duration / 1000) : Math.round(duration);
    const durationText = formatVoiceTime(durationSeconds);
    const transcriptText = String(message.transcript_text || "").trim();
    return `
      <div class="message-media message-voice" data-voice-player data-duration="${durationSeconds}" style="--voice-progress:0%">
        <div class="message-voice-control">
          <button class="voice-play-button" type="button" data-voice-toggle title="播放语音" ${src ? "" : "disabled"}>
            <span class="voice-play-icon"></span>
          </button>
          <button class="voice-track" type="button" data-voice-seek title="拖动播放进度" ${src ? "" : "disabled"}>
            <span class="voice-wave">${voiceWaveBars()}</span>
          </button>
          <span class="voice-meta">
            <span class="voice-time"><span data-voice-elapsed>0:00</span><span>/</span><span data-voice-total>${durationText}</span></span>
            ${transcriptText ? `<button class="voice-transcript-toggle" type="button" data-voice-transcript-toggle aria-expanded="false">转文字</button>` : ""}
          </span>
        </div>
        ${src ? `<audio class="voice-audio" preload="metadata" src="${escapeHtml(src)}"></audio>` : `<div class="voice-unavailable">暂无可播放语音</div>`}
        ${transcriptText ? `<div class="voice-transcript" data-voice-transcript hidden>${escapeHtml(transcriptText)}</div>` : ""}
      </div>
    `;
  }
  if (kind === "video") {
    if (src) {
      return `
        <figure class="message-media message-video">
          <video controls preload="metadata" src="${escapeHtml(src)}"></video>
        </figure>
      `;
    }
    return `
      <div class="message-media message-media-placeholder">
        <span>视频</span>
        <strong>暂无可预览视频</strong>
      </div>
    `;
  }
  if (kind === "file") {
    return `
      <div class="message-media message-file">
        <span>文件</span>
        <strong>${escapeHtml(label || "附件")}</strong>
        ${src ? `<a href="${escapeHtml(src)}" target="_blank" rel="noopener">打开</a>` : ""}
      </div>
    `;
  }
  return `<div class="message-text">${escapeHtml(bodyText || "")}</div>`;
}

function stableSenderAliasesFor(side) {
  return side === "a"
    ? ["USER_A", "自己", "参与者A", "朋友A", "男方", "用户 A"]
    : ["USER_B", "对方", "参与者B", "朋友B", "女方", "用户 B"];
}

function senderAliasesFor(side) {
  const configured = side === "a"
    ? [participantALabel(), profile().participant_a_role, profile().support_score_negative_label]
    : [participantBLabel(), profile().participant_b_role, profile().support_score_positive_label];
  const stable = stableSenderAliasesFor(side);
  return new Set([...configured, ...stable].filter(Boolean).map((item) => String(item).trim()));
}

function messageSenderSide(message) {
  const explicitSide = String(message.sender_side || message.senderSide || "").trim().toLowerCase();
  if (["a", "b"].includes(explicitSide)) return explicitSide;
  if (["user_a", "participant_a"].includes(explicitSide)) return "a";
  if (["user_b", "participant_b"].includes(explicitSide)) return "b";

  const sender = String(message.sender || "").trim();
  if (senderAliasesFor("a").has(sender)) return "a";
  if (senderAliasesFor("b").has(sender)) return "b";
  if (explicitSide === "system") return "system";
  return "system";
}

function messageSenderLabel(message, side) {
  const sender = String(message.sender || "").trim();
  if (side === "a") {
    return sender && !stableSenderAliasesFor("a").includes(sender) ? sender : participantALabel();
  }
  if (side === "b") {
    return sender && !stableSenderAliasesFor("b").includes(sender) ? sender : participantBLabel();
  }
  return sender || "系统";
}

function renderMessage(message) {
  const side = messageSenderSide(message);
  const sender = messageSenderLabel(message, side);
  const { body, quote } = splitMessageQuote(message.text || "");
  const kind = String(message.kind || "");
  const content = ["image", "emoji", "voice", "video", "file"].includes(kind)
    ? renderMessageMedia(message, body)
    : `<div class="message-text">${escapeHtml(body || "")}</div>`;
  return `
    <article class="message-row ${side}">
      <div class="message-meta">
        <span>${escapeHtml(sender)}</span>
        <span>${formatDateTime(message.time)}</span>
        <span>${escapeHtml(message.kind || "")}</span>
      </div>
      ${content}
      ${quote ? `<div class="message-quote">${escapeHtml(quote)}</div>` : ""}
    </article>
  `;
}

function setPkStarted(isStarted) {
  els.pkWorkspace?.classList.toggle("pk-started", isStarted);
  els.pkLayout?.classList.toggle("pk-started", isStarted);
}

function setPkHasOutput(hasOutput) {
  els.pkWorkspace?.classList.toggle("pk-has-output", hasOutput);
  els.pkLayout?.classList.toggle("pk-has-output", hasOutput);
}

function enterPkWorkspace({ revealResult = false, focus = true } = {}) {
  setPkStarted(true);
  els.pkStartScreen.classList.add("hidden");
  els.pkResult.classList.toggle("hidden", !revealResult);
  setPkHasOutput(revealResult);
  if (focus) {
    els.pkRoundInput.focus();
  }
}

function resetPkWorkspace() {
  setPkStarted(false);
  setPkHasOutput(false);
  els.pkResult.classList.add("hidden");
  els.pkResult.innerHTML = `<div class="empty py-12">等待输入分歧内容。系统会显示支持评分、双方论点、共同点和下一步沟通建议。</div>`;
  els.pkStartScreen.classList.remove("hidden");
}

function setAgentWorkspaceActive(isActive) {
  els.agentLayout?.classList.toggle("has-workspace", isActive);
}

function setAgentRunning(isRunning, { stopRequested = false } = {}) {
  state.agentRunning = Boolean(isRunning);
  state.agentStopRequested = Boolean(stopRequested);
  updateAgentRunButton();
}

function updateAgentRunButton() {
  if (!els.agentButton) return;
  els.agentButton.disabled = false;
  els.agentButton.classList.toggle("is-running", state.agentRunning);
  els.agentButton.title = state.agentRunning ? "停止" : "发送";
  els.agentButton.setAttribute("aria-label", state.agentRunning ? "停止当前 Agent 任务" : "发送");
  els.agentButton.innerHTML = state.agentRunning
    ? `<span class="stop-square" aria-hidden="true"></span><span class="sr-only">停止</span>`
    : `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="5 3 19 12 5 21 5 3"/></svg><span class="sr-only">发送</span>`;
}

function stopAgentRun() {
  if (!state.agentRunning) return;
  state.agentStopRequested = true;
  state.agentAbortController?.abort();
  state.agentAbortController = null;
  state.agentRunRequestId += 1;
  renderAgentStoppedWorkspace();
  setAgentRunning(false, { stopRequested: true });
}

function agentStoppedPayload() {
  return {
    source: "v2_streaming",
    status: "stopped",
    activity: [{
      type: "error",
      step_id: "agent_stopped",
      label: "已停止当前 Agent 任务",
      status: "failed",
    }],
  };
}

function renderAgentWorkspace(html) {
  setAgentWorkspaceActive(true);
  els.agentResult.innerHTML = html;
}

function renderAgentWorkspaceStack() {
  rememberAgentDetailsState();
  setAgentWorkspaceActive(true);
  const root = ensureAgentWorkspaceRoot();
  if (!state.agentWorkspaceItems.length) {
    root.innerHTML = "";
    return;
  }
  const expectedKeys = new Set();
  state.agentWorkspaceItems.forEach((item, index) => {
    const isLatest = index === state.agentWorkspaceItems.length - 1;
    const itemKey = agentWorkspaceItemKey(item, index);
    expectedKeys.add(itemKey);
    let section = findAgentWorkspaceSection(root, itemKey, item.previousDomKey);
    if (!section) {
      section = createAgentWorkspaceSection();
    }
    root.appendChild(section);
    updateAgentWorkspaceRun(section, item, index, isLatest, itemKey);
  });
  Array.from(root.children).forEach((child) => {
    if (child.classList.contains("agent-workspace-run") && !expectedKeys.has(child.dataset.agentWorkspaceItemId || "")) {
      child.remove();
    }
  });
}

function ensureAgentWorkspaceRoot() {
  let root = els.agentResult.querySelector(":scope > .agent-workspace-stack");
  if (!root) {
    els.agentResult.innerHTML = "";
    root = document.createElement("div");
    root.className = "agent-workspace-stack";
    els.agentResult.appendChild(root);
  }
  return root;
}

function agentWorkspaceItemKey(item = {}, index = 0) {
  return String(item.domKey || item.id || `workspace_${index}`);
}

function findAgentWorkspaceSection(root, itemKey, previousKey = "") {
  return Array.from(root.children).find((child) => (
    child.classList.contains("agent-workspace-run")
    && (child.dataset.agentWorkspaceItemId === itemKey || (previousKey && child.dataset.agentWorkspaceItemId === previousKey))
  ));
}

function createAgentWorkspaceSection() {
  const section = document.createElement("section");
  section.className = "agent-workspace-run";
  const details = document.createElement("details");
  const summary = document.createElement("summary");
  const title = document.createElement("span");
  const status = document.createElement("em");
  const content = document.createElement("div");
  content.className = "agent-workspace-run-content";
  summary.append(title, status);
  details.append(summary, content);
  section.append(details);
  return section;
}

function updateAgentWorkspaceRun(section, item, index, isLatest, itemKey) {
  const details = section.querySelector(":scope > details");
  const summary = details.querySelector(":scope > summary");
  const content = details.querySelector(":scope > .agent-workspace-run-content");
  const detailsKey = `workspace_${item.id || index}`;
  const previousDetailsKey = details.dataset.agentContextKey || "";
  const wasLatest = section.classList.contains("latest");
  if (previousDetailsKey && previousDetailsKey !== detailsKey) {
    transferAgentDetailsOpenState(previousDetailsKey, detailsKey);
  }
  section.dataset.agentWorkspaceItemId = itemKey;
  section.classList.toggle("latest", isLatest);
  section.classList.toggle("archived", !isLatest);
  details.dataset.agentContextKey = detailsKey;
  if (!details.dataset.agentInitialized) {
    details.open = isLatest || state.agentWorkspaceContextOpen.has(detailsKey);
    details.dataset.agentInitialized = "1";
  } else if (isLatest) {
    details.open = true;
  } else if (wasLatest && !state.agentWorkspaceContextOpen.has(detailsKey)) {
    details.open = false;
  }
  summary.querySelector("span").textContent = item.title || `结果 ${index + 1}`;
  summary.querySelector("em").textContent = item.status || "";
  updateAgentWorkspaceRunContent(content, item);
}

function updateAgentWorkspaceRunContent(content, item = {}) {
  if (item.payload) {
    updateAgentPayloadRegions(content, item.payload);
    return;
  }
  ["artifacts", "activity", "process", "context"].forEach((region) => removeAgentWorkspaceRegion(content, region));
  setElementHtml(ensureAgentWorkspaceRegion(content, "custom"), item.html || "");
}

function ensureAgentWorkspaceRegion(content, name) {
  let region = Array.from(content.children).find((child) => child.dataset.agentRegion === name);
  if (!region) {
    region = document.createElement("div");
    region.className = `agent-workspace-region agent-workspace-region-${name}`;
    region.dataset.agentRegion = name;
    content.appendChild(region);
  } else {
    content.appendChild(region);
  }
  return region;
}

function removeAgentWorkspaceRegion(content, name) {
  Array.from(content.children).forEach((child) => {
    if (child.dataset.agentRegion === name) child.remove();
  });
}

function setElementHtml(element, html) {
  const nextHtml = String(html || "");
  if (element.__agentHtml === nextHtml) return;
  element.innerHTML = nextHtml;
  element.__agentHtml = nextHtml;
}

function updateAgentPayloadRegions(content, payload = {}) {
  if (isAgentStreamingPayload(payload)) {
    const activity = Array.isArray(payload.activity) ? payload.activity.filter(Boolean) : [];
    if (!activity.length) return;
    removeAgentWorkspaceRegion(content, "custom");
    updateAgentActivityRegion(ensureAgentWorkspaceRegion(content, "activity"), payload);
    return;
  }
  removeAgentWorkspaceRegion(content, "custom");
  const artifactsRegion = ensureAgentWorkspaceRegion(content, "artifacts");
  setElementHtml(artifactsRegion, renderAgentArtifactRegion(payload));
  updateAgentActivityRegion(ensureAgentWorkspaceRegion(content, "activity"), payload);
  updateAgentIntermediateRegion(ensureAgentWorkspaceRegion(content, "process"), payload);
  updateAgentContextRegion(ensureAgentWorkspaceRegion(content, "context"), payload);
}

function isAgentStreamingPayload(payload = {}) {
  return payload.source === "v2_streaming" && ["running", "stopped"].includes(payload.status);
}

function renderAgentArtifactRegion(payload = {}) {
  const artifacts = normalizeAgentArtifacts(payload);
  const hasPrimaryArtifacts = artifacts.some((artifact) => ["chart", "image", "report", "comic_book", "slide_deck"].includes(artifact.artifact_type));
  if (hasPrimaryArtifacts) return renderAgentArtifacts(artifacts);
  return `<div class="empty">${agentWorkspaceEmptyMessage(payload)}</div>`;
}

function agentWorkspaceEmptyMessage(payload = {}) {
  const isRunning = payload.status === "running" || payload.source === "v2_streaming";
  if (payload.intent === "image_generation") return "图片没有生成成功，原因和检查项在下方。";
  if (payload.status === "failed" || payload.error) return "Agent 没有生成可展示产物，错误和执行过程在下方。";
  if (isRunning) return "工作区正在运行，当前步骤在下方更新。";
  if (payload.unsupported_request) return "当前没有可调用的漫画/图片生成工具。";
  return "这轮没有可绘制图表，相关上下文已放在下方。";
}

function updateAgentActivityRegion(region, payload = {}) {
  const activity = Array.isArray(payload.activity) ? payload.activity.filter(Boolean) : [];
  if (!activity.length) {
    region.innerHTML = "";
    region.__agentHtml = "";
    return;
  }
  let details = region.querySelector(":scope > details.agent-activity");
  const activityKey = `${agentContextKey(payload)}_activity`;
  if (!details) {
    details = document.createElement("details");
    details.className = "agent-activity";
    const summary = document.createElement("summary");
    summary.append(document.createElement("span"), document.createElement("em"));
    details.append(summary, document.createElement("ol"));
    region.appendChild(details);
    details.open = state.agentWorkspaceContextOpen.has(activityKey);
  }
  const previousKey = details.dataset.agentContextKey || "";
  if (previousKey && previousKey !== activityKey) {
    transferAgentDetailsOpenState(previousKey, activityKey);
    details.open = details.open || state.agentWorkspaceContextOpen.has(activityKey);
  }
  details.dataset.agentContextKey = activityKey;
  details.querySelector("summary span").textContent = "执行过程";
  details.querySelector("summary em").textContent = payload.source || "agent";
  setElementHtml(details.querySelector("ol"), activity.map((item) => `
    <li class="${escapeHtml(item.status || "")}">
      <span>${escapeHtml(activityIconLabel(item))}</span>
      <div>
        <strong>${escapeHtml(item.label || item.type || "步骤")}${renderAgentActivityTime(item)}</strong>
        ${renderAgentActivityDetail(item)}
      </div>
    </li>
  `).join(""));
}

function updateAgentIntermediateRegion(region, payload = {}) {
  const outputs = normalizeAgentIntermediateOutputs(payload);
  if (!outputs.length) {
    region.innerHTML = "";
    region.__agentHtml = "";
    return;
  }
  const contextKey = `${agentContextKey(payload)}_process`;
  let details = region.querySelector(":scope > details.agent-process");
  if (!details) {
    details = document.createElement("details");
    details.className = "agent-process";
    const summary = document.createElement("summary");
    summary.textContent = "过程输出";
    const body = document.createElement("div");
    body.className = "agent-process-body";
    details.append(summary, body);
    region.appendChild(details);
    details.open = state.agentWorkspaceContextOpen.has(contextKey);
  }
  const previousKey = details.dataset.agentContextKey || "";
  if (previousKey && previousKey !== contextKey) {
    transferAgentDetailsOpenState(previousKey, contextKey);
    details.open = details.open || state.agentWorkspaceContextOpen.has(contextKey);
  }
  details.dataset.agentContextKey = contextKey;
  setElementHtml(details.querySelector(".agent-process-body"), renderAgentIntermediateOutputs(outputs));
}

function updateAgentContextRegion(region, payload = {}) {
  const contextKey = agentContextKey(payload);
  let details = region.querySelector(":scope > details.agent-context");
  if (!details) {
    details = document.createElement("details");
    details.className = "agent-context";
    const summary = document.createElement("summary");
    summary.textContent = "上下文与运行信息";
    const body = document.createElement("div");
    body.className = "agent-context-body";
    details.append(summary, body);
    region.appendChild(details);
    details.open = state.agentWorkspaceContextOpen.has(contextKey);
  }
  const previousKey = details.dataset.agentContextKey || "";
  if (previousKey && previousKey !== contextKey) {
    transferAgentDetailsOpenState(previousKey, contextKey);
    details.open = details.open || state.agentWorkspaceContextOpen.has(contextKey);
  }
  details.dataset.agentContextKey = contextKey;
  setElementHtml(details.querySelector(".agent-context-body"), renderAgentContextBody(payload));
}

function transferAgentDetailsOpenState(previousKey, nextKey) {
  if (!previousKey || !nextKey || previousKey === nextKey) return;
  if (state.agentWorkspaceContextOpen.has(previousKey)) {
    state.agentWorkspaceContextOpen.add(nextKey);
  }
}

function rememberAgentDetailsState() {
  if (!els.agentResult) return;
  els.agentResult.querySelectorAll("details[data-agent-context-key]").forEach((details) => {
    const run = details.parentElement;
    if (run?.classList.contains("agent-workspace-run") && run.classList.contains("latest")) return;
    setAgentDetailsOpenState(details.dataset.agentContextKey || "", details.open);
  });
}

function setAgentDetailsOpenState(key, isOpen) {
  if (!key) return;
  if (isOpen) state.agentWorkspaceContextOpen.add(key);
  else state.agentWorkspaceContextOpen.delete(key);
}

function pushAgentWorkspaceResult(payload) {
  const pendingIndex = state.agentWorkspaceItems.findIndex((item) => item.pending);
  const pendingItem = pendingIndex >= 0 ? state.agentWorkspaceItems[pendingIndex] : null;
  const previousDomKey = pendingItem ? agentWorkspaceItemKey(pendingItem, pendingIndex) : "";
  if (pendingIndex >= 0) {
    state.agentWorkspaceItems.splice(pendingIndex, 1);
  }
  const title = agentWorkspaceTitle(payload);
  state.agentWorkspaceItems.push({
    id: payload.run_id || `local_${Date.now()}`,
    previousDomKey,
    title,
    status: payload.status || payload.source || "completed",
    payload,
  });
  renderAgentWorkspaceStack();
}

function renderAgentPendingWorkspace(content, title = "Agent 运行中") {
  setAgentWorkspaceActive(true);
  const existing = state.agentWorkspaceItems.findIndex((item) => item.pending);
  const isPayload = content && typeof content === "object" && !Array.isArray(content);
  const item = {
    id: "agent_pending",
    title,
    status: isPayload ? content.status || "running" : "running",
    html: isPayload ? "" : content,
    payload: isPayload ? content : null,
    pending: true,
  };
  if (existing >= 0) state.agentWorkspaceItems[existing] = item;
  else state.agentWorkspaceItems.push(item);
  renderAgentWorkspaceStack();
}

function renderAgentStoppedWorkspace() {
  setAgentWorkspaceActive(true);
  const existing = state.agentWorkspaceItems.findIndex((item) => item.pending);
  const item = {
    id: `agent_stopped_${Date.now()}`,
    title: "已停止",
    status: "stopped",
    payload: agentStoppedPayload(),
    pending: false,
  };
  if (existing >= 0) state.agentWorkspaceItems[existing] = item;
  else state.agentWorkspaceItems.push(item);
  renderAgentWorkspaceStack();
}

function replaceAgentWorkspaceWith(payload) {
  state.agentWorkspaceItems = agentWorkspaceItemsFromHistory(payload);
  renderAgentWorkspaceStack();
}

function agentWorkspaceItemsFromHistory(payload = {}) {
  const rawItems = Array.isArray(payload.workspace_items) ? payload.workspace_items.filter(Boolean) : [];
  const items = rawItems.map((item, index) => {
    const itemPayload = item.payload && typeof item.payload === "object" ? item.payload : {};
    return {
      id: item.id || `${payload.run_id || "history"}_${index + 1}`,
      title: item.title || agentWorkspaceTitle(itemPayload) || `工作区结果 ${index + 1}`,
      status: item.status || itemPayload.status || item.source || "completed",
      payload: normalizeHistoryWorkspacePayload(itemPayload, payload),
      pending: false,
    };
  }).filter((item) => item.payload && Object.keys(item.payload).length);
  if (items.length) return items;
  return [{
    id: payload.run_id || `history_${Date.now()}`,
    title: agentWorkspaceTitle(payload),
    status: payload.status || payload.source || "completed",
    payload,
  }];
}

function normalizeHistoryWorkspacePayload(itemPayload = {}, recordPayload = {}) {
  return {
    ...itemPayload,
    source: itemPayload.source || recordPayload.source,
    run_id: itemPayload.run_id || recordPayload.run_id,
    safety: itemPayload.safety || recordPayload.safety || {},
    evidence_summary: itemPayload.evidence_summary || recordPayload.evidence_summary || {},
    rag_meta: itemPayload.rag_meta || recordPayload.rag_meta || {},
  };
}

function agentWorkspaceTitle(payload = {}) {
  const artifacts = normalizeAgentArtifacts(payload);
  const primary = artifacts.find((artifact) => artifact.artifact_type !== "evidence_list");
  return primary?.title || payload.run_id || "Agent 结果";
}

function clearAgentWorkspace() {
  els.agentResult.innerHTML = "";
  state.agentWorkspaceItems = [];
  state.agentWorkspaceContextOpen = new Set();
  setAgentWorkspaceActive(false);
}

function closeHistoryMenus(exceptMenu = null) {
  [
    [els.pkHistoryMenu, els.pkHistoryToggle],
    [els.agentHistoryMenu, els.agentHistoryToggle],
  ].forEach(([menu, toggle]) => {
    if (!menu || menu === exceptMenu) return;
    menu.classList.add("hidden");
    toggle?.setAttribute("aria-expanded", "false");
  });
}

function toggleHistoryMenu(menu, toggle) {
  if (!menu) return;
  const shouldOpen = menu.classList.contains("hidden");
  closeHistoryMenus(shouldOpen ? menu : null);
  menu.classList.toggle("hidden", !shouldOpen);
  toggle?.setAttribute("aria-expanded", String(shouldOpen));
}

function updateHistoryLabel(select, labelEl, placeholder) {
  if (!select || !labelEl) return;
  const option = select.options[select.selectedIndex];
  labelEl.textContent = option?.value ? option.textContent : placeholder;
  labelEl.classList.toggle("is-placeholder", !option?.value);
}

function compactHistoryText(value, fallback = "未命名记录", limit = 34) {
  const text = String(value || "").replace(/\s+/g, " ").trim() || fallback;
  if (text.length <= limit) return text;
  return `${text.slice(0, limit - 1)}…`;
}

function renderHistoryMenu(menu, items, selectedValue, emptyText, renderLabel, onSelect, onDelete) {
  if (!menu) return;
  if (!items.length) {
    menu.innerHTML = `<div class="history-empty">${escapeHtml(emptyText)}</div>`;
    return;
  }
  menu.innerHTML = items.map((item) => {
    const value = String(item.session_id || item.run_id || "");
    const label = renderLabel(item);
    const selected = value === String(selectedValue || "");
    return `
      <div class="history-option-row${selected ? " selected" : ""}" role="option" aria-selected="${selected}" data-history-value="${escapeHtml(value)}">
        <button type="button" class="history-option" data-history-select="${escapeHtml(value)}">
          <span>${escapeHtml(label)}</span>
        </button>
        <button type="button" class="history-delete" data-history-delete="${escapeHtml(value)}" title="删除记录" aria-label="删除记录">×</button>
      </div>
    `;
  }).join("");
  menu.querySelectorAll("[data-history-select]").forEach((button) => {
    button.addEventListener("click", () => onSelect(button.dataset.historySelect || ""));
  });
  menu.querySelectorAll("[data-history-delete]").forEach((button) => {
    button.addEventListener("click", (event) => {
      event.stopPropagation();
      onDelete(button.dataset.historyDelete || "");
    });
  });
}

function pkHistoryLabel(session) {
  const input = compactHistoryText(session.first_input || session.title, "PK 记录");
  const time = formatDateTime(session.created_at || session.updated_at);
  return `${input} · ${time}`;
}

function agentHistoryLabel(run) {
  const runId = String(run.run_id || "");
  const input = compactHistoryText(run.first_user_input || run.task || runId.slice(0, 8), "Agent 记录");
  const time = formatDateTime(run.created_at);
  return `${input} · ${time}`;
}

function agentArtifactTypeLabel(type) {
  const labels = {
    chart: "图表",
    evidence_list: "证据",
    image: "图片",
    report: "报告",
    comic_book: "漫画书",
    slide_deck: "幻灯片",
    pptx_export: "PPT",
  };
  return labels[type] || type;
}

function renderPkHistoryMenu() {
  renderHistoryMenu(
    els.pkHistoryMenu,
    state.pkHistory,
    els.pkLoadSelect.value,
    "暂无历史 PK 记录",
    pkHistoryLabel,
    (sessionId) => {
      els.pkLoadSelect.value = sessionId;
      updateHistoryLabel(els.pkLoadSelect, els.pkHistoryLabel, "加载历史 PK 记录");
      renderPkHistoryMenu();
      closeHistoryMenus();
    },
    deletePkSession,
  );
}

function renderAgentHistoryMenu() {
  renderHistoryMenu(
    els.agentHistoryMenu,
    state.agentRuns,
    els.agentRunSelect.value,
    "暂无历史 Agent 记录",
    agentHistoryLabel,
    (runId) => {
      els.agentRunSelect.value = runId;
      updateHistoryLabel(els.agentRunSelect, els.agentHistoryLabel, "载入历史剖析 Run");
      renderAgentHistoryMenu();
      closeHistoryMenus();
    },
    deleteAgentRun,
  );
}

async function continuePk() {
  const message = els.pkRoundInput.value.trim();
  const attachments = state.pkAttachments || [];
  if (!message && !attachments.length) {
    enterPkWorkspace({ revealResult: true });
    els.pkResult.innerHTML = `<div class="empty text-neon-red">请输入争议事实描述、观点补充或上传图片。</div>`;
    return;
  }
  const attachmentText = attachmentLabel(attachments);
  const requestMessage = message || `用户上传图片：${attachmentText}`;
  enterPkWorkspace({ revealResult: true, focus: false });
  els.pkResult.innerHTML = `
    <div class="empty">
      <div class="empty-icon-waves"></div>
      <p>系统正在拆解分歧内容并评估支持偏移...</p>
    </div>
  `;
  const request = {
    message: requestMessage,
    speaker: state.pkPerspective,
    perspective: state.pkPerspective,
    pk_mode: "mediator",
    attachments,
    limit: 8,
  };
  let renderedPreview = false;
  try {
    try {
      const previewPayload = await postJson("/api/pk/preview", state.pkSessionId ? { ...request, session_id: state.pkSessionId } : request);
      els.pkResult.innerHTML = renderPkResult(previewPayload);
      updatePkSupport(previewPayload.evaluation?.support_score);
      renderedPreview = true;
    } catch (previewError) {
      els.pkResult.innerHTML = `
        <div class="empty">
          <div class="empty-icon-waves"></div>
          <p>本地预判暂不可用，正在等待 AI 评判...</p>
        </div>
      `;
    }
    const payload = state.pkSessionId
      ? await postJson("/api/pk/round", { ...request, session_id: state.pkSessionId })
      : await postJson("/api/pk/start", request);
    state.pkSessionId = payload.session_id;
    els.pkRoundInput.value = "";
    clearAttachments("pk");
    els.pkResult.innerHTML = renderPkResult(payload);
    updatePkSupport(payload.evaluation?.support_score);
    await loadPkSessions();
  } catch (error) {
    const errorHtml = `<div class="empty text-neon-red">AI 评估失败，已保留本地结果：${escapeHtml(error.message)}</div>`;
    if (renderedPreview) {
      els.pkResult.insertAdjacentHTML("afterbegin", errorHtml);
    } else {
      els.pkResult.innerHTML = errorHtml;
    }
  }
}

async function loadPkSessions() {
  const payload = await fetchJson("/api/pk/sessions?limit=50");
  const current = state.pkSessionId || els.pkLoadSelect.value;
  const sessions = payload.sessions || [];
  state.pkHistory = sessions;
  els.pkLoadSelect.innerHTML = `<option value="">加载历史 PK 记录</option>`;
  sessions.forEach((session) => {
    const option = document.createElement("option");
    option.value = String(session.session_id || "");
    option.textContent = pkHistoryLabel(session);
    els.pkLoadSelect.appendChild(option);
  });
  els.pkLoadSelect.value = sessions.some((session) => String(session.session_id || "") === current) ? current : "";
  updateHistoryLabel(els.pkLoadSelect, els.pkHistoryLabel, "加载历史 PK 记录");
  renderPkHistoryMenu();
}

async function loadSelectedPkSession() {
  const sessionId = els.pkLoadSelect.value;
  if (!sessionId) {
    return;
  }
  enterPkWorkspace({ revealResult: true, focus: false });
  els.pkResult.innerHTML = `<div class="empty">载入历史 PK 记录中...</div>`;
  try {
    const payload = await fetchJson(`/api/pk/sessions/${encodeURIComponent(sessionId)}`);
    const record = payload.session || {};
    state.pkSessionId = record.session_id;
    els.pkLoadSelect.value = state.pkSessionId;
    updateHistoryLabel(els.pkLoadSelect, els.pkHistoryLabel, "加载历史 PK 记录");
    renderPkHistoryMenu();
    state.pkPerspective = normalizePerspective(record.perspective || "joint");
    setDotGroup(els.pkPerspectiveButtons, "pkPerspective", state.pkPerspective);
    els.pkResult.innerHTML = renderLoadedPkSession(payload);
    updatePkSupport(payload.evaluation?.support_score);
    showPage("pk");
  } catch (error) {
    els.pkResult.innerHTML = `<div class="empty text-neon-red">加载失败：${escapeHtml(error.message)}</div>`;
  }
}

async function deletePkSession(sessionId) {
  if (!sessionId) return;
  if (!window.confirm("删除这条 PK 历史记录？")) return;
  try {
    await deleteJson(`/api/pk/sessions/${encodeURIComponent(sessionId)}`);
    if (state.pkSessionId === sessionId) {
      state.pkSessionId = null;
      resetPkWorkspace();
      updatePkSupport(null);
    }
    if (els.pkLoadSelect.value === sessionId) {
      els.pkLoadSelect.value = "";
      updateHistoryLabel(els.pkLoadSelect, els.pkHistoryLabel, "加载历史 PK 记录");
    }
    await loadPkSessions();
  } catch (error) {
    enterPkWorkspace({ revealResult: true, focus: false });
    els.pkResult.classList.remove("hidden");
    els.pkResult.insertAdjacentHTML("afterbegin", `<div class="empty text-neon-red">删除 PK 记录失败：${escapeHtml(error.message)}</div>`);
  }
}

function updatePkSupport(score) {
  const container = document.querySelector(".support-meter");
  if (!container) return;

  if (score === null || score === undefined || Number.isNaN(Number(score))) {
    els.pkSupportMarker.style.setProperty("--support", "50%");
    container.style.setProperty("--meter-left-width", "50%");
    container.style.setProperty("--meter-right-width", "50%");
    els.pkSupportText.textContent = "天平中立";
    return;
  }

  // Normalizing -100 (Negative, Side A / Blue) and 100 (Positive, Side B / Red) to 0% and 100%
  const value = Math.max(-100, Math.min(100, Number(score)));
  const percent = ((value + 100) / 2).toFixed(1);
  els.pkSupportMarker.style.setProperty("--support", `${percent}%`);

  // Calculate colliding energy widths for the left/right pulse waves
  // Scale with tension: higher absolute support squeezes out the opposing wave
  const leftPercent = percent;
  const rightPercent = 100 - percent;
  container.style.setProperty("--meter-left-width", `${leftPercent}%`);
  container.style.setProperty("--meter-right-width", `${rightPercent}%`);

  const absVal = Math.abs(value);
  const sideLabel = value > 10
    ? (profile().support_score_positive_label || participantBLabel())
    : value < -10
      ? (profile().support_score_negative_label || participantALabel())
      : "关系天平中立";

  els.pkSupportText.textContent = value > 10
    ? `偏向 ${sideLabel} (支持度 ${fmt(absVal)}%)`
    : value < -10
      ? `偏向 ${sideLabel} (支持度 ${fmt(absVal)}%)`
      : "双方理据势均力敌";
}

function renderPkResult(payload) {
  const evaluation = payload.evaluation || payload.round?.evaluation || {};
  const heuristic = payload.heuristic || {};
  const reactionA = heuristic.likely_reactions?.[participantALabel()] || heuristic.likely_reactions?.USER_A || heuristic.likely_reactions?.["自己"] || [];
  const reactionB = heuristic.likely_reactions?.[participantBLabel()] || heuristic.likely_reactions?.USER_B || heuristic.likely_reactions?.["对方"] || [];
  const evidence = payload.evidence || [];
  const isLocalPreview = payload.source === "local_preview";
  const resultTitle = isLocalPreview
    ? "本地结果（等待 AI 覆盖）"
    : payload.source === "heuristic_fallback"
      ? "本地兜底结果"
      : "AI 结果";
  return `
    <article class="pk-summary">
      <div class="row-title" style="margin-bottom:8px;">
        <span style="color:var(--neon-yellow);font-weight:600;">${resultTitle}</span>
        <span style="font-family:var(--font-mono);font-size:0.75rem;opacity:0.5;">Session ID: ${escapeHtml(payload.session_id || state.pkSessionId || "--").slice(0, 8)}</span>
      </div>
      <p style="text-indent:2em; font-size:0.85rem; line-height:1.6; color:#fff;">${escapeHtml(evaluation.summary || "争议评估中。")}</p>
    </article>
    ${isLocalPreview ? `<div class="empty" style="padding:0.75rem 1rem;margin-bottom:1rem;">AI 正在评判中，完成后会自动覆盖本地结果。</div>` : ""}

    <div class="pk-columns">
      ${renderPkBlock(`${pkSideALabel()}立场逻辑支点`, [evaluation.participant_a_case || evaluation.male_case || "未检出明文主张"])}
      ${renderPkBlock(`${pkSideBLabel()}立场逻辑支点`, [evaluation.participant_b_case || evaluation.female_case || "未检出明文主张"])}
    </div>

    ${renderPkBlock("多方利益共识共同点 (Common Ground)", [evaluation.common_ground].filter(Boolean))}
    ${renderPkBlock("情绪认知陷阱与主观偏差提示", evaluation.emotional_bias_notes || [])}
    ${renderPkBlock(`推荐讨论话题`, evaluation.recommended_argument_topics || [])}
    ${renderPkBlock("破冰试探与引导提问", evaluation.next_questions || [])}
    ${renderPkBlock("AI 中立行为改善建议 (Suggested Next Step)", [evaluation.suggested_next_step].filter(Boolean))}

    ${reactionA.length || reactionB.length ? `
      <div class="pk-columns">
        ${renderPkBlock(`${participantALabel()}情绪预判演练`, reactionA)}
        ${renderPkBlock(`${participantBLabel()}情绪预判演练`, reactionB)}
      </div>
    ` : ""}

    <div class="chips">
      ${chip(`Stance: ${evaluation.stance || "neutral"}`)}
      ${chip(`分析轮次: ${payload.round?.round || 1}`)}
      ${chip(`证据底本 sessions: ${payload.evidence_summary?.matched_sessions ?? 0}`)}
      ${Object.entries(payload.evidence_summary?.finding_counts || {}).map(([key, count]) => chip(`${key} ${count}`)).join("")}
    </div>

    <div class="pk-evidence">
      <div style="font-size:0.72rem; color:var(--text-muted); margin-bottom:2px; font-weight:600;">裁决引证会话基础:</div>
      ${
        evidence.length
          ? evidence.slice(0, 5).map((item) => `<p><strong>#${item.session_id ?? "--"} ${escapeHtml(item.chunk_type || "证据")}</strong> ${escapeHtml((item.text || "").slice(0, 180))}</p>`).join("")
          : `<p style="color:var(--text-muted)">暂无可作为证据的历史互动片段。</p>`
      }
    </div>
  `;
}

function renderLoadedPkSession(payload) {
  const record = payload.session || {};
  const rounds = record.rounds || [];
  const inputs = rounds.flatMap((round) => round.inputs?.length ? round.inputs : [round]);
  return `
    ${renderPkResult(payload)}
    <section class="pk-block" style="margin-top:1.5rem; background:rgba(4,9,16,0.6);">
      <h3 style="color:var(--neon-blue);">本次 PK 输入历史</h3>
      <ul style="max-height:200px; overflow-y:auto; padding-right:4px;">
        ${inputs.map((item, index) => `
          <li style="font-size:0.75rem; margin-bottom:8px; line-height:1.4;">
            <strong>[第${index + 1}轮] 视角: ${item.perspective || "共同"}</strong> -
            <span style="color:#fff;">${escapeHtml(item.local_message || item.message || "")}</span>
          </li>
        `).join("")}
      </ul>
    </section>
  `;
}

function renderPkBlock(title, items) {
  return `
    <section class="pk-block">
      <h3>${escapeHtml(title)}</h3>
      <ul>
        ${(items || []).filter(Boolean).map((item) => `<li>${escapeHtml(item)}</li>`).join("") || "<li>系统未分析出明确数据。</li>"}
      </ul>
    </section>
  `;
}

function setDotGroup(buttons, stateKey, value) {
  value = normalizePerspective(value);
  state[stateKey] = value;
  buttons.forEach((button) => {
    const buttonValue = button.dataset.pkPerspective;
    button.classList.toggle("active", buttonValue === value);
  });
}

function setConfigStatus(message, isError = false) {
  if (!els.agentConfigStatus) return;
  els.agentConfigStatus.textContent = message;
  els.agentConfigStatus.classList.toggle("text-neon-red", Boolean(isError));
}

function setObjectStatus(message, isError = false) {
  if (!els.objectCreateStatus) return;
  els.objectCreateStatus.textContent = message;
  els.objectCreateStatus.classList.toggle("text-neon-red", Boolean(isError));
}

function openObjectCreateDialog() {
  if (!els.objectCreateDialog) return;
  if (els.objectCreateForm) els.objectCreateForm.reset();
  if (els.objectSelfName) els.objectSelfName.value = ["用户 A", "USER_A"].includes(participantALabel()) ? "自己" : participantALabel();
  if (els.objectOpponentName) els.objectOpponentName.value = ["用户 B", "USER_B"].includes(participantBLabel()) ? "对方" : participantBLabel();
  if (els.objectRelationshipType) els.objectRelationshipType.value = profile().relationship_type || "romantic";
  renderRedactionRows([
    { label: "姓名", raw: "" },
    { label: "地址", raw: "" },
    { label: "银行卡号", raw: "" },
    { label: "微信号", raw: "" },
  ]);
  setObjectStatus("");
  els.objectCreateDialog.showModal();
  loadObjectWorkspace().catch((error) => renderObjectPipelineError(error.message));
}

function renderRedactionRows(rows = []) {
  if (!els.objectRedactionRows) return;
  const safeRows = rows.length ? rows : [{ label: "其他", raw: "" }];
  els.objectRedactionRows.innerHTML = safeRows.map((row, index) => redactionRowTemplate(row, index)).join("");
}

function redactionRowTemplate(row = {}, index = 0) {
  const label = row.label || "其他";
  const raw = row.raw || "";
  return `
    <div class="object-redaction-row" data-redaction-row>
      <input class="custom-input input-sm" data-redaction-raw type="text" value="${escapeHtml(raw)}" placeholder="原文" />
      <select class="custom-select select-sm" data-redaction-label>
        ${["姓名", "地址", "银行卡号", "手机号", "身份证", "微信号", "其他"].map((option) => `
          <option value="${escapeHtml(option)}" ${option === label ? "selected" : ""}>${escapeHtml(option)}</option>
        `).join("")}
      </select>
      <button class="object-redaction-remove" data-redaction-remove type="button" title="删除" aria-label="删除脱敏行">×</button>
    </div>
  `;
}

function addRedactionRow() {
  if (!els.objectRedactionRows) return;
  els.objectRedactionRows.insertAdjacentHTML("beforeend", redactionRowTemplate({ label: "其他", raw: "" }));
}

function collectRedactionEntries() {
  return Array.from(els.objectRedactionRows?.querySelectorAll("[data-redaction-row]") || [])
    .map((row) => ({
      raw: row.querySelector("[data-redaction-raw]")?.value.trim() || "",
      label: row.querySelector("[data-redaction-label]")?.value || "其他",
    }))
    .filter((entry) => entry.raw);
}

function readSelectedFile(input, { required = false } = {}) {
  const file = input?.files?.[0];
  if (!file) {
    if (required) throw new Error("请选择聊天 JSON 文件");
    return Promise.resolve("");
  }
  return file.text();
}

async function createObjectFromDialog() {
  const chatText = await readSelectedFile(els.objectChatFile, { required: true });
  const transcriptText = await readSelectedFile(els.objectTranscriptFile);
  const payload = {
    relationship_type: els.objectRelationshipType?.value || "romantic",
    self_name: els.objectSelfName?.value.trim() || "自己",
    opponent_name: els.objectOpponentName?.value.trim() || "对方",
    chat_json_text: chatText,
    transcripts_jsonl_text: transcriptText,
    redaction_entries: collectRedactionEntries(),
  };
  const result = await postJson("/api/objects", payload);
  state.activeObject = result;
  await loadObjectWorkspace().catch(() => renderObjectPipeline(result));
  setObjectStatus("对象已创建。");
  setConfigStatus(`当前对象：${result.opponent_name || result.object_id}`);
}

function objectDisplayName(object) {
  if (!object) return "";
  const name = object.display_name || object.opponent_name || object.object_id || "";
  const selfName = object.self_name || "";
  return selfName ? `${name} / ${selfName}` : name;
}

function renderObjectSwitch(activeId = "") {
  if (!els.objectSwitchSelect) return;
  const objects = Array.isArray(state.objects) ? state.objects : [];
  if (!objects.length) {
    els.objectSwitchSelect.innerHTML = `<option value="">未选择</option>`;
    els.objectSwitchSelect.value = "";
    els.objectSwitchSelect.disabled = true;
    return;
  }
  els.objectSwitchSelect.disabled = false;
  els.objectSwitchSelect.innerHTML = objects
    .map((object) => {
      const objectId = object.object_id || "";
      const label = objectDisplayName(object) || objectId;
      return `<option value="${escapeHtml(objectId)}">${escapeHtml(label)}</option>`;
    })
    .join("");
  els.objectSwitchSelect.value = activeId || objects.find((object) => object.active)?.object_id || objects[0]?.object_id || "";
}

async function loadObjectWorkspace() {
  const listing = await fetchJson("/api/objects");
  state.objects = Array.isArray(listing.objects) ? listing.objects : [];
  const active = await fetchJson("/api/objects/active");
  state.activeObject = active.object_id ? active : null;
  renderObjectSwitch(state.activeObject?.object_id || listing.active_object_id || "");
  renderObjectPipeline(state.activeObject, { force: true, preserveScroll: false });
  return state.activeObject;
}

async function activateObject(objectId) {
  const id = String(objectId || "").trim();
  if (!id || id === state.activeObject?.object_id) return;
  stopObjectPolling();
  setConfigStatus("正在切换对象...");
  const result = await postJson(`/api/objects/${encodeURIComponent(id)}/activate`, {});
  state.activeObject = result;
  renderObjectSwitch(result.object_id);
  renderObjectPipeline(result, { force: true, preserveScroll: false });
  await reloadAll();
  setConfigStatus(`当前对象：${result.opponent_name || result.object_id}`);
}

function renderObjectPipelineError(message) {
  if (!els.objectPipelinePanel) return;
  delete els.objectPipelinePanel.dataset.pipelineSignature;
  els.objectPipelinePanel.innerHTML = `<div class="empty text-neon-red">${escapeHtml(message || "对象状态载入失败")}</div>`;
}

function objectPipelineSignature(object) {
  if (!object || !object.object_id) return "empty";
  const pipeline = object.pipeline || {};
  const steps = pipeline.steps || {};
  const order = pipeline.step_order || Object.keys(steps);
  return JSON.stringify({
    object_id: object.object_id || "",
    opponent_name: object.opponent_name || "",
    self_name: object.self_name || "",
    relationship_type: object.relationship_type || "",
    order,
    steps: order.map((stepId) => {
      const step = steps[stepId] || {};
      return [
        stepId,
        step.label || "",
        step.status || "pending",
        step.error || "",
      ];
    }),
  });
}

function objectPipelineScrollSnapshot() {
  const stepList = els.objectPipelinePanel?.querySelector(".object-step-list");
  return {
    dialogTop: els.objectCreateDialog?.scrollTop || 0,
    stepListTop: stepList?.scrollTop || 0,
  };
}

function restoreObjectPipelineScroll(snapshot) {
  if (!snapshot) return;
  requestAnimationFrame(() => {
    const stepList = els.objectPipelinePanel?.querySelector(".object-step-list");
    if (stepList) stepList.scrollTop = snapshot.stepListTop || 0;
    if (els.objectCreateDialog?.open) els.objectCreateDialog.scrollTop = snapshot.dialogTop || 0;
  });
}

function renderObjectPipeline(object, { force = false, preserveScroll = true } = {}) {
  if (!els.objectPipelinePanel) return;
  const signature = objectPipelineSignature(object);
  if (!force && els.objectPipelinePanel.dataset.pipelineSignature === signature) return;
  const scrollSnapshot = preserveScroll ? objectPipelineScrollSnapshot() : null;
  els.objectPipelinePanel.dataset.pipelineSignature = signature;
  if (!object || !object.object_id) {
    els.objectPipelinePanel.innerHTML = `<div class="empty">尚未创建对象。</div>`;
    restoreObjectPipelineScroll(scrollSnapshot);
    return;
  }
  const pipeline = object.pipeline || {};
  const steps = pipeline.steps || {};
  const order = pipeline.step_order || Object.keys(steps);
  const running = order.some((stepId) => ["queued", "running"].includes(steps[stepId]?.status));
  els.objectPipelinePanel.innerHTML = `
    <div class="object-pipeline-head">
      <div class="object-pipeline-title">
        <strong>${escapeHtml(object.opponent_name || object.object_id)}</strong>
        <span>${escapeHtml(object.self_name || "自己")} / ${escapeHtml(object.relationship_type || "")} / ${escapeHtml(object.object_id || "")}</span>
      </div>
      <button class="btn btn-primary btn-sm" type="button" data-object-run-all ${running ? "disabled" : ""}>全部执行</button>
    </div>
    <div class="object-step-list">
      ${order.map((stepId) => {
        const step = steps[stepId] || { step_id: stepId, label: stepId, status: "pending" };
        const status = step.status || "pending";
        return `
          <div class="object-step" data-status="${escapeHtml(status)}">
            <span class="object-step-dot" aria-hidden="true"></span>
            <span class="object-step-label">${escapeHtml(step.label || stepId)}</span>
            <button class="btn btn-navy btn-sm" type="button" data-object-step="${escapeHtml(stepId)}" ${["queued", "running"].includes(status) ? "disabled" : ""}>执行</button>
            ${step.error ? `<div class="object-step-error">${escapeHtml(step.error)}</div>` : ""}
          </div>
        `;
      }).join("")}
    </div>
  `;
  restoreObjectPipelineScroll(scrollSnapshot);
}

async function refreshObjectPipeline(options = {}) {
  if (!state.activeObject?.object_id) return null;
  const payload = await fetchJson(`/api/objects/${encodeURIComponent(state.activeObject.object_id)}/pipeline/status`);
  state.activeObject = { ...state.activeObject, pipeline: payload };
  renderObjectPipeline(state.activeObject, options);
  return payload;
}

function startObjectPolling() {
  stopObjectPolling();
  state.objectPollTimer = window.setInterval(() => {
    refreshObjectPipeline()
      .then((status) => {
        const steps = status?.steps || {};
        const running = Object.values(steps).some((step) => ["queued", "running"].includes(step?.status));
        if (!running) stopObjectPolling();
      })
      .catch((error) => {
        stopObjectPolling();
        renderObjectPipelineError(error.message);
      });
  }, 2000);
}

function stopObjectPolling() {
  if (state.objectPollTimer) {
    window.clearInterval(state.objectPollTimer);
    state.objectPollTimer = null;
  }
}

async function runObjectPipelineStep(stepId) {
  if (!state.activeObject?.object_id || !stepId) return;
  await postJson(`/api/objects/${encodeURIComponent(state.activeObject.object_id)}/pipeline/${encodeURIComponent(stepId)}/run`, {});
  await refreshObjectPipeline({ force: true }).catch(() => {});
  startObjectPolling();
}

async function runObjectPipelineAll() {
  if (!state.activeObject?.object_id) return;
  await postJson(`/api/objects/${encodeURIComponent(state.activeObject.object_id)}/pipeline/run-all`, {});
  await refreshObjectPipeline({ force: true }).catch(() => {});
  startObjectPolling();
}

function setProviderSelect(select, value) {
  if (!select) return;
  const fallback = select.options[0]?.value || "";
  const normalized = String(value || fallback).trim() || fallback;
  select.value = [...select.options].some((option) => option.value === normalized) ? normalized : fallback;
}

function renderProviderOptions(select, options = [], selectedValue = "") {
  if (!select) return;
  const safeOptions = Array.isArray(options) && options.length ? options : [
    { value: "deepseek", label: "DeepSeek" },
    { value: "autocode", label: "Autocode" },
    { value: "apimart", label: "APIMART" },
  ];
  select.innerHTML = safeOptions
    .map((option) => `<option value="${escapeHtml(option.value)}">${escapeHtml(option.label || option.value)}</option>`)
    .join("");
  setProviderSelect(select, selectedValue || safeOptions[0]?.value);
}

function providerMeta(provider) {
  return state.agentConfig?.provider_meta?.[provider] || {};
}

function providerConfig(provider) {
  return state.agentConfig?.provider_configs?.[provider] || {};
}

function scopedProviderConfig(provider, scope) {
  const scoped = scope === "image" ? state.agentConfig?.image_provider_configs : state.agentConfig?.text_provider_configs;
  return scoped?.[provider] || providerConfig(provider);
}

function providerDefaultModel(provider, scope) {
  const meta = providerMeta(provider);
  if (scope === "image") {
    return meta.default_image_model || "";
  }
  return meta.default_text_model || "";
}

function renderProviderFields(container, provider, scope) {
  if (!container || !provider) return;
  const meta = providerMeta(provider);
  const config = scopedProviderConfig(provider, scope);
  const label = meta.label || provider;
  const apiKeyEnv = scope === "image"
    ? (meta.image_api_key_env || meta.api_key_env || `${provider.toUpperCase()}_API_KEY`)
    : (meta.api_key_env || `${provider.toUpperCase()}_API_KEY`);
  const baseUrlEnv = meta.base_url_env || `${provider.toUpperCase()}_BASE_URL`;
  const baseValue = config.base_url || meta.default_base_url || "";
  const modelValue = scope === "image"
    ? config.image_model || meta.default_image_model || ""
    : config.model || meta.default_text_model || "";
  const modelKey = scope === "image" ? "image_model" : "model";
  const modelLabel = scope === "image" ? "图片模型" : "文本模型";
  const apiValue = config.api_key_display || "";
  const baseReadonly = !meta.base_url_editable;
  container.innerHTML = `
    <div class="config-provider-grid" data-provider-scope="${escapeHtml(scope)}" data-provider="${escapeHtml(provider)}">
      <label>
        <span>API Key</span>
        <input type="text" class="custom-input input-sm" data-provider-field="api_key" value="${escapeHtml(apiValue)}" placeholder="${escapeHtml(apiKeyEnv)}" autocomplete="off" />
      </label>
      <label>
        <span>Base URL</span>
        <input type="text" class="custom-input input-sm" data-provider-field="base_url" value="${escapeHtml(baseValue)}" placeholder="${escapeHtml(baseUrlEnv)}" ${baseReadonly ? "disabled" : ""} />
      </label>
      <label>
        <span>${escapeHtml(modelLabel)}</span>
        <input type="text" class="custom-input input-sm" data-provider-field="${escapeHtml(modelKey)}" value="${escapeHtml(modelValue)}" placeholder="${escapeHtml(providerDefaultModel(provider, scope))}" />
      </label>
      ${provider === "deepseek" && scope === "text" ? `
        <label>
          <span>Thinking</span>
          <input type="text" class="custom-input input-sm" data-provider-field="thinking" value="${escapeHtml(config.thinking || meta.default_thinking || "disabled")}" placeholder="disabled" />
        </label>
      ` : ""}
    </div>
    <div class="config-provider-note">${escapeHtml(label)}${baseReadonly && baseValue ? ` 固定使用 ${baseValue}` : " 需要填写服务商提供的 Base URL"}。</div>
  `;
}

function refreshProviderFieldViews() {
  renderProviderFields(els.configTextProviderFields, els.configTextProvider?.value, "text");
  renderProviderFields(els.configImageProviderFields, els.configImageProvider?.value, "image");
  const textModelField = els.configTextProviderFields?.querySelector("[data-provider-field='model']");
  const imageModelField = els.configImageProviderFields?.querySelector("[data-provider-field='image_model']");
  if (els.configTextModel && textModelField instanceof HTMLInputElement) {
    els.configTextModel.value = textModelField.value;
  }
  if (els.configImageModel && imageModelField instanceof HTMLInputElement) {
    els.configImageModel.value = imageModelField.value;
  }
}

function applyModelConfig(models = {}) {
  renderProviderOptions(els.configTextProvider, state.agentConfig?.text_provider_options || state.agentConfig?.provider_options, models.text_provider || models.agent_provider);
  renderProviderOptions(els.configImageProvider, state.agentConfig?.image_provider_options || state.agentConfig?.provider_options, models.image_provider);
  setProviderSelect(els.configTextProvider, models.text_provider || models.agent_provider);
  if (els.configTextModel) els.configTextModel.value = models.text_model || models.agent_model || models.personality_model || models.pk_model || "";
  setProviderSelect(els.configImageProvider, models.image_provider);
  if (els.configImageModel) els.configImageModel.value = models.image_model || "";
  if (els.configEmbeddingModel) els.configEmbeddingModel.value = models.embedding_model || "";
  refreshProviderFieldViews();
}

function readProviderConfig(container) {
  const grid = container?.querySelector(".config-provider-grid");
  if (!grid) return null;
  const provider = grid.dataset.provider;
  if (!provider) return null;
  const config = {};
  grid.querySelectorAll("[data-provider-field]").forEach((input) => {
    const key = input.dataset.providerField;
    if (!key || input.disabled) return;
    const value = input.value.trim();
    if (value || key !== "api_key") {
      config[key] = value;
    }
  });
  config.scope = grid.dataset.providerScope || "";
  return { provider, scope: config.scope, config };
}

function readProviderConfigs() {
  const result = {};
  [readProviderConfig(els.configTextProviderFields), readProviderConfig(els.configImageProviderFields)]
    .filter(Boolean)
    .forEach((item) => {
      const key = item.scope && result[item.provider] ? `${item.provider}_${item.scope}` : item.provider;
      result[key] = { provider: item.provider, ...(result[key] || {}), ...item.config };
    });
  return result;
}

function readModelConfig() {
  const textProviderConfig = readProviderConfig(els.configTextProviderFields)?.config || {};
  const imageProviderConfig = readProviderConfig(els.configImageProviderFields)?.config || {};
  return {
    text_provider: els.configTextProvider?.value || "deepseek",
    text_model: textProviderConfig.model || els.configTextModel?.value.trim() || "",
    image_provider: els.configImageProvider?.value || "apimart",
    image_model: imageProviderConfig.image_model || els.configImageModel?.value.trim() || "",
    embedding_model: els.configEmbeddingModel?.value.trim() || "",
  };
}

function applyPrivacyConfig(privacy = {}) {
  if (els.configAllowRawTextContext) {
    els.configAllowRawTextContext.checked = privacy.allow_raw_text_context === true;
  }
}

function readPrivacyConfig() {
  return {
    allow_raw_text_context: els.configAllowRawTextContext?.checked === true,
  };
}

async function loadAgentConfig() {
  const payload = await fetchJson("/api/agent/config");
  state.agentConfig = payload;
  if (els.agentUserConfigInput) {
    els.agentUserConfigInput.value = payload.user_md || "";
  }
  if (els.agentSoulConfigInput) {
    els.agentSoulConfigInput.value = payload.soul_md || "";
  }
  if (els.agentSoulTemplateSelect) {
    els.agentSoulTemplateSelect.value = payload.soul_template || "custom";
  }
  applyModelConfig(payload.models || {});
  applyPrivacyConfig(payload.privacy || {});
  setConfigStatus("配置已载入。保存后下一轮调用会使用新的 Markdown 和模型选择。");
  return payload;
}

function applySoulTemplate(template) {
  const templates = state.agentConfig?.soul_templates || {};
  if (!els.agentSoulConfigInput || !template || template === "custom" || !templates[template]) {
    return;
  }
  els.agentSoulConfigInput.value = templates[template];
}

async function saveAgentConfig() {
  const payload = await postJson("/api/agent/config", {
    soul_template: els.agentSoulTemplateSelect?.value || "custom",
    soul_md: els.agentSoulConfigInput?.value || "",
    user_md: els.agentUserConfigInput?.value || "",
    models: readModelConfig(),
    privacy: readPrivacyConfig(),
    provider_configs: readProviderConfigs(),
  });
  state.agentConfig = payload;
  if (els.agentSoulTemplateSelect) {
    els.agentSoulTemplateSelect.value = payload.soul_template || "custom";
  }
  applyModelConfig(payload.models || {});
  applyPrivacyConfig(payload.privacy || {});
  setConfigStatus("配置已保存。");
  renderAgentMessages();
  return payload;
}

function renderPersonalityResult(payload) {
  const evidence = payload.evidence || [];
  const label = payload.mode_label || "Agent";
  return `
    ${payload.answer ? renderPkBlock(`${label}回应`, [payload.answer]) : ""}
    ${payload.suggested_reply ? renderPkBlock("可改写发送的话", [payload.suggested_reply]) : ""}
    <div class="pk-columns">
      ${renderPkBlock("性格/情绪侧写", payload.observations || [])}
      ${renderPkBlock("着手修复动作", payload.repair_moves || [])}
    </div>
    <div class="chips" style="margin:8px 0;">
      ${chip(`模式: ${label}`)}
      ${chip(`来源: ${payload.source === "llm" ? "AI" : "本地兜底"}`)}
      ${chip(`证明链 sessions: ${payload.evidence_summary?.matched_sessions ?? 0}`)}
    </div>
    ${payload.caveats?.length ? renderPkBlock("注意事项", payload.caveats) : ""}
    <div class="pk-evidence">
      <div style="font-size:0.72rem; color:var(--text-muted); margin-bottom:2px; font-weight:600;">相关脱敏证据:</div>
      ${
        evidence.length
          ? evidence.slice(0, 4).map((item) => `<p><strong>#${item.session_id ?? "--"} ${escapeHtml(item.chunk_type || "证据")}</strong> ${escapeHtml((item.text || "").slice(0, 160))}</p>`).join("")
          : `<p style="color:var(--text-muted)">暂无匹配证据，本轮主要基于你输入的上下文对话。</p>`
      }
    </div>
  `;
}

async function runAgent() {
  if (state.agentRunning) {
    stopAgentRun();
    return;
  }
  if (state.agentAttachmentReadPromise) {
    try {
      await state.agentAttachmentReadPromise;
    } catch {
      return;
    }
  }
  const task = els.agentInput.value.trim();
  const attachments = state.agentAttachments || [];
  if (!task && !attachments.length) {
    renderAgentPendingWorkspace(`<div class="empty text-neon-red">请输入要让 Agent 分析的问题或上传图片。</div>`, "输入为空");
    return;
  }
  const attachmentText = attachmentLabel(attachments);
  const taskText = task || `用户上传图片：${attachmentText}`;
  const attachmentPayload = attachments.map((item) => ({ ...item }));
  const confirmLongTask = isAgentLongTask(taskText)
    ? window.confirm("这个任务可能会生成多页漫画、幻灯片或多张图片，耗时和额度会更高。确认继续执行？")
    : true;
  if (!confirmLongTask) {
    renderAgentPendingWorkspace(`<div class="empty">已取消长任务，本轮没有调用工具。</div>`, "已取消");
    return;
  }
  state.agentMessages.push({ role: "user", content: taskText, attachments: attachmentDisplayPayloads(attachmentPayload) });
  setAgentWorkspaceActive(true);
  renderAgentMessages();
  els.agentInput.value = "";
  clearAttachments("agent");
  const controller = new AbortController();
  const requestId = state.agentRunRequestId + 1;
  state.agentRunRequestId = requestId;
  state.agentAbortController = controller;
  setAgentRunning(true);
  renderAgentPendingWorkspace(`
    <div class="empty">
      <div class="empty-icon-waves"></div>
      <p>Agent 正在生成工作区...</p>
    </div>
  `);
  const requestPayload = agentChatRequestPayload({
    attachmentPayload,
    taskText,
  });
  try {
    const payload = await runAgentWithEvents(requestPayload, { signal: controller.signal });
    if (requestId !== state.agentRunRequestId || controller.signal.aborted) return;
    applyAgentFinalPayload(payload);
    loadAgentRuns().catch(() => {});
  } catch (error) {
    if (isAbortError(error)) {
      if (requestId === state.agentRunRequestId) {
        renderAgentStoppedWorkspace();
      }
    } else {
      renderAgentPendingWorkspace(`<div class="empty text-neon-red">Agent 数据流意外终止：${escapeHtml(error.message)}</div>`, "Agent 运行失败");
    }
  } finally {
    if (requestId === state.agentRunRequestId) {
      state.agentAbortController = null;
      setAgentRunning(false);
    }
  }
}

function agentChatRequestPayload({ attachmentPayload, taskText }) {
  return {
    messages: state.agentMessages,
    run_id: state.agentRunId,
    attachments: attachmentPayload,
    limit: 8,
    use_llm: true,
    confirm_long_task: isAgentLongTask(taskText),
  };
}

async function runAgentWithChatFallback(requestPayload, options = {}) {
  return postJson("/api/agent/chat", requestPayload, options);
}

async function runAgentWithEvents(requestPayload, options = {}) {
  if (!window.ReadableStream) {
    return runAgentWithChatFallback(requestPayload, options);
  }
  const response = await fetch("/api/agent/chat-events", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(requestPayload),
    signal: options.signal,
  });
  if (!response.ok || !response.body) {
    return runAgentWithChatFallback(requestPayload, options);
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finalPayload = null;
  const activity = [];
  const streamStartedAt = performance.now();
  const streamToolStartedAt = new Map();
  let activityTimer = null;
  const renderStreamingActivity = () => {
    const now = performance.now();
    activity.forEach((item) => {
      if (item.status === "running" && item.started_at_ms) {
        item.duration_seconds = Math.max(0, (now - item.started_at_ms) / 1000);
      }
    });
    renderAgentPendingWorkspace({
      source: "v2_streaming",
      status: "running",
      activity,
      workspace_answer: "",
    }, "Agent 正在运行");
  };
  activityTimer = window.setInterval(renderStreamingActivity, 1000);
  const applyEvent = (item) => {
    if (item.event === "agent.message.update" && item.message) {
      const activityItem = agentActivityFromStreamMessage(item.message, {
        startedAt: streamStartedAt,
        toolStartedAt: streamToolStartedAt,
      });
      if (activityItem) {
        upsertAgentActivity(activity, activityItem);
        renderStreamingActivity();
      }
    }
    if (item.event === "artifact.created" && item.artifact) {
      upsertAgentActivity(activity, {
        type: "artifact",
        label: `生成产物：${item.artifact.title || item.artifact.artifact_type || "artifact"}`,
        status: item.artifact.status || "completed",
        artifact_id: item.artifact.artifact_id,
        artifact_type: item.artifact.artifact_type,
        step_id: `artifact_${item.artifact.artifact_id || item.artifact.artifact_type || activity.length}`,
        elapsed_seconds: elapsedSince(streamStartedAt),
      });
      renderStreamingActivity();
    }
    if (item.event === "agent.final") {
      finalPayload = item.final || item.display?.final || null;
    }
    if (item.event === "error") {
      throw new Error(item.content || item.detail || "Agent event stream failed");
    }
  };

  try {
    while (true) {
      if (options.signal?.aborted) throw new DOMException("Agent request aborted", "AbortError");
      const { value, done } = await reader.read();
      buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";
      for (const line of lines) {
        if (!line.trim()) continue;
        applyEvent(JSON.parse(line));
      }
      if (done) break;
    }
    if (buffer.trim()) {
      applyEvent(JSON.parse(buffer));
    }
  } finally {
    if (activityTimer) window.clearInterval(activityTimer);
    try {
      reader.releaseLock();
    } catch {
      // Ignore reader cleanup failures after abort.
    }
  }
  if (options.signal?.aborted) throw new DOMException("Agent request aborted", "AbortError");
  if (!finalPayload) {
    return runAgentWithChatFallback(requestPayload, options);
  }
  return finalPayload;
}

function elapsedSince(startedAt) {
  if (!startedAt) return null;
  return Math.max(0, (performance.now() - startedAt) / 1000);
}

function upsertAgentActivity(activity, item) {
  if (!item || !Array.isArray(activity)) return;
  const index = item.step_id ? activity.findIndex((existing) => existing.step_id === item.step_id) : -1;
  if (index < 0 && item.step_id) {
    freezeRunningAgentActivities(activity, item.step_id);
  }
  if (item.status === "running") {
    freezeRunningAgentActivities(activity, item.step_id);
  }
  if (!item.step_id) {
    if (item.status === "running" && !item.started_at_ms) item.started_at_ms = performance.now();
    activity.push(item);
    return;
  }
  if (index < 0) {
    if (item.status === "running" && !item.started_at_ms) item.started_at_ms = performance.now();
    if (item.status && item.status !== "running" && item.elapsed_seconds == null) item.elapsed_seconds = 0;
    activity.push(item);
    return;
  }
  const existing = activity[index] || {};
  const startedAt = existing.started_at_ms || item.started_at_ms || null;
  const isTerminal = item.status && item.status !== "running";
  const elapsedSeconds = isTerminal && startedAt
    ? elapsedSince(startedAt)
    : existing.elapsed_seconds ?? item.elapsed_seconds;
  const durationSeconds = isTerminal && startedAt
    ? elapsedSince(startedAt)
    : existing.duration_seconds ?? item.duration_seconds;
  activity[index] = {
    ...existing,
    ...item,
    elapsed_seconds: elapsedSeconds,
    duration_seconds: durationSeconds,
    started_at_ms: item.status === "running" ? (startedAt || performance.now()) : null,
  };
}

function freezeRunningAgentActivities(activity, exceptStepId = null) {
  if (!Array.isArray(activity)) return;
  activity.forEach((item) => {
    if (!item || item.status !== "running" || (exceptStepId && item.step_id === exceptStepId)) return;
    const startedAt = item.started_at_ms;
    if (startedAt) {
      const duration = elapsedSince(startedAt);
      item.elapsed_seconds = duration;
      item.duration_seconds = duration;
    }
    item.status = "completed";
    item.started_at_ms = null;
  });
}

function formatDuration(seconds) {
  const value = Number(seconds);
  if (!Number.isFinite(value)) return "";
  if (value < 1) return `${Math.max(0.1, value).toFixed(1)}s`;
  if (value < 60) return `${value.toFixed(1)}s`;
  const minutes = Math.floor(value / 60);
  const rest = Math.round(value % 60);
  return `${minutes}m ${rest}s`;
}

function agentActivityFromStreamMessage(message = {}, timing = {}) {
  const content = message.content || {};
  if (message.type === "thinking") {
    if (content && typeof content === "object" && content.type === "routing") {
      return {
        type: "routing",
        step_id: content.step_id || "route",
        label: content.label || `选择工具：${content.selected_tool || "工具路由"}`,
        status: content.status || "completed",
        route: content.route,
        selected_tool: content.selected_tool,
        reason: content.reason,
        started_at_ms: null,
      };
    }
    if (content && typeof content === "object" && content.type === "progress") {
      const stepId = content.step_id || `${content.tool || "step"}_${content.label || "progress"}`;
      const startedAt = content.status === "running" ? performance.now() : null;
      return {
        type: "progress",
        ...content,
        step_id: stepId,
        label: content.label || "执行工具步骤",
        status: content.status || "running",
        started_at_ms: startedAt,
      };
    }
    return { type: "thinking", step_id: "agent_start", label: "开始运行 Agent", status: "running", started_at_ms: performance.now() };
  }
  if (message.type === "tool_call") {
    const now = performance.now();
    if (content.tool && timing.toolStartedAt) {
      timing.toolStartedAt.set(content.tool, now);
    }
    return {
      type: "tool_call",
      step_id: `tool_${content.tool || "unknown"}`,
      label: `调用工具：${content.tool || "unknown"}`,
      tool: content.tool,
      status: "running",
      started_at_ms: now,
    };
  }
  if (message.type === "tool_result") {
    const toolStartedAt = content.tool && timing.toolStartedAt ? timing.toolStartedAt.get(content.tool) : null;
    return {
      type: "tool_result",
      step_id: `tool_${content.tool || "unknown"}`,
      label: `工具返回：${content.tool || "unknown"}`,
      tool: content.tool,
      success: content.success,
      status: content.success === false ? "failed" : "completed",
      duration_seconds: toolStartedAt ? elapsedSince(toolStartedAt) : null,
      artifact_count: (content.artifacts || []).length,
      error: content.error || "",
    };
  }
  if (message.type === "error") {
    return { type: "error", step_id: "agent_error", label: "Agent 运行异常", status: "failed", error: String(content || "") };
  }
  return null;
}

function applyAgentFinalPayload(payload) {
  state.agentRunId = payload.run_id || state.agentRunId;
  const assistantContent = agentAssistantChatContent(payload);
  if (Array.isArray(payload.messages) && payload.messages.length) {
    state.agentMessages = payload.messages.map((message, index) => {
      if (index === payload.messages.length - 1 && message.role === "assistant") {
        const fallbackContent = isAgentWorkspaceAck(message.content) ? "" : message.content || "";
        return { ...message, content: assistantContent || fallbackContent };
      }
      return message;
    }).filter((message) => message.role !== "assistant" || agentMessageHasVisibleContent(message));
  } else if (assistantContent) {
    state.agentMessages.push({ role: "assistant", content: assistantContent });
  }
  renderAgentMessages();
  pushAgentWorkspaceResult(payload);
}

function agentMessageHasVisibleContent(message = {}) {
  const hasText = String(message.content || "").trim();
  const hasAttachments = Array.isArray(message.attachments) && message.attachments.length;
  return Boolean(hasText || hasAttachments);
}

function agentAssistantChatContent(payload = {}) {
  const workspaceAnswer = Array.isArray(payload.workspace_answer)
    ? payload.workspace_answer.filter(Boolean).join("\n\n")
    : String(payload.workspace_answer || "").trim();
  const answer = String(payload.answer || "").trim();
  if (workspaceAnswer) return workspaceAnswer;
  if (answer && !isAgentWorkspaceAck(answer)) return answer;
  if (payload.error) return `运行失败：${payload.error}`;
  return "";
}

function isAgentWorkspaceAck(value) {
  const text = String(value || "").trim();
  return [
    "好的，图和上下文放工作区了。",
    "好的，图放工作区了。",
    "图片生成好了，放工作区了。",
    "好的，用到的上下文放工作区了。",
    "好的，结果放工作区了。",
    "好的，Agent 已完成。",
  ].includes(text);
}

function isAgentLongTask(task) {
  const text = String(task || "").toLowerCase();
  return [
    "漫画书",
    "绘本",
    "多页",
    "可翻页",
    "连续剧情",
    "分镜书",
    "故事册",
    "slide",
    "slides",
    "slide deck",
    "ppt",
    "pptx",
    "幻灯片",
    "演示文稿",
  ].some((term) => text.includes(term));
}

function agentContextKey(payload = {}) {
  return String(payload.run_id || payload.source || "current_agent_context");
}

function normalizeAgentArtifacts(payload = {}) {
  const artifacts = Array.isArray(payload.artifacts) ? payload.artifacts.filter(Boolean) : [];
  if (artifacts.length) return artifacts.map((artifact, index) => normalizeAgentArtifact(artifact, index)).filter(Boolean);

  const charts = payload.charts || (payload.chart ? [payload.chart] : []);
  const images = payload.images || [];
  const evidence = payload.evidence || [];
  return [
    ...images.map((image, index) => ({
      artifact_id: `legacy_image_${index + 1}`,
      artifact_type: "image",
      title: "生成图片",
      status: "completed",
      content: image,
    })),
    ...charts.map((chart, index) => ({
      artifact_id: `legacy_chart_${index + 1}`,
      artifact_type: "chart",
      title: chart?.title || "Agent 图表",
      status: "completed",
      content: { chart },
    })),
    ...(evidence.length ? [{
      artifact_id: "legacy_evidence_1",
      artifact_type: "evidence_list",
      title: "检索证据",
      status: "completed",
      content: {
        results: evidence,
        evidence_summary: payload.evidence_summary || {},
        rag_meta: payload.rag_meta || {},
      },
    }] : []),
  ].filter(Boolean);
}

function normalizeAgentArtifact(artifact, index = 0) {
  if (!artifact || typeof artifact !== "object") return null;
  const content = artifact.content && typeof artifact.content === "object" ? artifact.content : {};
  const artifactType = artifact.artifact_type || artifact.type || "report";
  const contentPages = Array.isArray(content.pages) ? content.pages : [];
  const pages = Array.isArray(artifact.pages) ? artifact.pages : contentPages;
  return {
    ...artifact,
    artifact_id: artifact.artifact_id || `artifact_${index + 1}`,
    artifact_type: artifactType,
    status: artifact.status || "completed",
    title: artifact.title || content.title || "Agent 产物",
    content,
    pages: artifactType === "comic_book" ? pages.map(normalizeAgentComicPage) : pages,
  };
}

function normalizeAgentIntermediateOutputs(payload = {}) {
  const latestMessageOutputs = (payload.messages || [])
    .slice()
    .reverse()
    .find((message) => message?.role === "assistant" && Array.isArray(message?.intermediate_outputs))
    ?.intermediate_outputs;
  const candidates = [
    payload.intermediate_outputs,
    payload.final_response?.intermediate_outputs,
    payload.local_result?.intermediate_outputs,
    latestMessageOutputs,
  ];
  const outputs = [];
  const seen = new Set();
  candidates.forEach((items) => {
    if (!Array.isArray(items)) return;
    items.forEach((item) => {
      const normalized = normalizeAgentIntermediateOutput(item);
      if (!normalized) return;
      const key = JSON.stringify(normalized);
      if (seen.has(key)) return;
      seen.add(key);
      outputs.push(normalized);
    });
  });
  return outputs.slice(0, 12);
}

function normalizeAgentIntermediateOutput(item) {
  if (!item || typeof item !== "object") return null;
  const type = String(item.type || "").trim();
  const allowed = new Set([
    "rag_queries",
    "rag_evidence_summary",
    "visual_plan",
    "image_prompt",
    "comic_plan",
    "comic_page_prompts",
    "image_generation_summary",
  ]);
  if (!allowed.has(type)) return null;
  const content = item.content;
  if (content === null || content === undefined || content === "") return null;
  return {
    type,
    label: String(item.label || agentIntermediateOutputLabel(type)).trim(),
    content,
  };
}

function agentIntermediateOutputLabel(type) {
  return {
    rag_queries: "RAG 检索词",
    rag_evidence_summary: "RAG 证据摘要",
    visual_plan: "视觉计划",
    image_prompt: "图片生成提示词",
    comic_plan: "漫画书分镜计划",
    comic_page_prompts: "逐页图片提示词",
    image_generation_summary: "图片生成结果",
  }[type] || "过程输出";
}

function renderAgentIntermediateOutputs(outputs) {
  return outputs.map((item) => `
    <article class="agent-process-output">
      <h4>
        <span>${escapeHtml(agentIntermediateOutputLabel(item.type))}</span>
        <em>${escapeHtml(item.type)}</em>
      </h4>
      ${renderAgentIntermediateContent(item.content, item.type)}
    </article>
  `).join("");
}

function renderAgentIntermediateContent(content, type = "") {
  if (type === "rag_queries") return renderAgentIntermediateQueries(content);
  if (type === "comic_page_prompts") return renderAgentIntermediatePagePrompts(content);
  if (type === "image_prompt" && typeof content === "string") {
    return `<pre class="agent-process-prompt">${escapeHtml(content)}</pre>`;
  }
  if (type === "image_generation_summary" && content && typeof content === "object" && !Array.isArray(content)) {
    return renderAgentIntermediateSummary(content);
  }
  if (content && typeof content === "object") {
    return renderAgentIntermediateObject(content);
  }
  return `<pre>${escapeHtml(String(content || ""))}</pre>`;
}

function renderAgentIntermediateQueries(content) {
  const queries = Array.isArray(content) ? content : Array.isArray(content?.queries) ? content.queries : [];
  const meta = content && typeof content === "object" && !Array.isArray(content)
    ? Object.entries(content).filter(([key]) => key !== "queries")
    : [];
  return `
    ${queries.length ? `
      <ul class="agent-process-list">
        ${queries.map((query) => `<li>${escapeHtml(query)}</li>`).join("")}
      </ul>
    ` : `<p class="agent-process-muted">没有记录检索词。</p>`}
    ${meta.length ? renderAgentIntermediateObject(Object.fromEntries(meta)) : ""}
  `;
}

function renderAgentIntermediatePagePrompts(content) {
  const pagePrompts = Array.isArray(content)
    ? content
    : Array.isArray(content?.page_prompts)
      ? content.page_prompts
      : [];
  if (!pagePrompts.length) return renderAgentIntermediateObject(content);
  return `
    <ol class="agent-process-page-prompts">
      ${pagePrompts.map((page, index) => `
        <li>
          <strong>${escapeHtml(page?.title || `第 ${page?.page_no || index + 1} 页`)}</strong>
          <pre>${escapeHtml(page?.prompt || "")}</pre>
        </li>
      `).join("")}
    </ol>
  `;
}

function renderAgentIntermediateSummary(content) {
  const imageUrl = content.image_url || content.url || "";
  return `
    ${renderAgentIntermediateObject(content)}
    ${imageUrl ? `<a class="agent-process-link" href="${escapeHtml(imageUrl)}" target="_blank" rel="noopener">打开生成图片</a>` : ""}
  `;
}

function renderAgentIntermediateObject(value) {
  if (Array.isArray(value)) {
    if (!value.length) return "";
    return `
      <ul class="agent-process-list">
        ${value.map((item) => `<li>${renderAgentIntermediateValue(item)}</li>`).join("")}
      </ul>
    `;
  }
  if (!value || typeof value !== "object") {
    return `<pre>${escapeHtml(String(value || ""))}</pre>`;
  }
  const entries = Object.entries(value).filter(([, entryValue]) => {
    if (entryValue === null || entryValue === undefined || entryValue === "") return false;
    if (Array.isArray(entryValue) && !entryValue.length) return false;
    return true;
  });
  if (!entries.length) return "";
  return `
    <dl class="agent-process-kv">
      ${entries.map(([key, entryValue]) => `
        <dt>${escapeHtml(key)}</dt>
        <dd>${renderAgentIntermediateValue(entryValue)}</dd>
      `).join("")}
    </dl>
  `;
}

function renderAgentIntermediateValue(value) {
  if (Array.isArray(value)) {
    if (!value.length) return "";
    if (value.every((item) => item === null || ["string", "number", "boolean"].includes(typeof item))) {
      return `<span>${escapeHtml(value.map((item) => String(item)).join(" · "))}</span>`;
    }
    return `<pre>${escapeHtml(JSON.stringify(value, null, 2))}</pre>`;
  }
  if (value && typeof value === "object") {
    return `<pre>${escapeHtml(JSON.stringify(value, null, 2))}</pre>`;
  }
  return `<span>${escapeHtml(String(value))}</span>`;
}

function renderAgentArtifacts(artifacts) {
  const primary = artifacts.filter((artifact) => artifact.artifact_type !== "evidence_list");
  return primary.map(renderAgentArtifact).join("");
}

function renderAgentArtifact(artifact) {
  if (artifact.artifact_type === "chart") {
    const chart = agentArtifactChart(artifact);
    return chart?.kind === "table" ? "" : renderAgentChart(chart || {});
  }
  if (artifact.artifact_type === "image") {
    return renderAgentGeneratedImages([agentArtifactImage(artifact)]);
  }
  if (artifact.artifact_type === "report") {
    return renderAgentReportArtifact(artifact);
  }
  if (artifact.artifact_type === "comic_book") {
    return renderAgentComicBookArtifact(artifact);
  }
  if (artifact.artifact_type === "slide_deck") {
    return renderAgentSlideDeckArtifact(artifact);
  }
  if (artifact.artifact_type === "pptx_export") {
    return renderAgentUnsupportedArtifact(artifact);
  }
  return "";
}

function agentArtifactChart(artifact) {
  const content = artifact?.content || {};
  return content.chart || artifact.chart || content;
}

function agentArtifactCharts(artifacts) {
  return artifacts
    .filter((artifact) => artifact.artifact_type === "chart")
    .map(agentArtifactChart)
    .filter(Boolean);
}

function agentArtifactImage(artifact) {
  const content = artifact?.content || {};
  const image = {
    ...content,
    title: artifact.title || content.title,
    image_url: content.image_url || artifact.image_url,
    url: content.url || artifact.url,
    image_path: content.image_path || artifact.image_path,
    model: content.model || artifact.model,
  };
  return {
    ...image,
    image_url: agentImageUrlFromItem(image),
  };
}

function agentImageFilenameFromPath(path) {
  const text = String(path || "").trim();
  if (!text || text.includes("\0")) return "";
  const filename = text.split(/[\\/]/).filter(Boolean).pop() || "";
  if (!filename || filename === "." || filename === ".." || filename.includes("..")) return "";
  return filename;
}

function agentImageUrlFromPath(path) {
  const filename = agentImageFilenameFromPath(path);
  return filename ? `/api/agent/images/${encodeURIComponent(filename)}` : "";
}

function agentImageUrlFromItem(item = {}) {
  const localUrl = agentImageUrlFromPath(item.image_path || item.file_path || item.path);
  const url = item.image_url || item.url;
  if (localUrl && (!url || String(url).startsWith("/api/agent/images/"))) return localUrl;
  return url || localUrl || item.remote_image_url || "";
}

function normalizeAgentComicPage(page = {}) {
  if (!page || typeof page !== "object") return page;
  const metadata = page.metadata && typeof page.metadata === "object" ? page.metadata : {};
  const image = {
    image_url: page.image_url || metadata.image_url,
    url: page.url || metadata.url,
    remote_image_url: page.remote_image_url || metadata.remote_image_url,
    image_path: page.image_path || metadata.image_path,
    file_path: page.file_path || metadata.file_path,
    path: page.path || metadata.path,
  };
  return {
    ...page,
    image_url: agentImageUrlFromItem(image),
  };
}

function agentArtifactEvidence(artifacts, payload = {}) {
  const evidenceArtifact = artifacts.find((artifact) => artifact.artifact_type === "evidence_list");
  const content = evidenceArtifact?.content || {};
  return content.results || payload.evidence || [];
}

function renderAgentReportArtifact(artifact) {
  const content = artifact.content || {};
  const sections = Array.isArray(content.sections) ? content.sections : [];
  const body = content.body || content.answer || content.summary || "";
  return `
    <section class="agent-workspace-note agent-artifact-report">
      <div class="row-title">
        <span>${escapeHtml(artifact.title || "分析报告")}</span>
        <span class="badge">${escapeHtml(artifact.status || "completed")}</span>
      </div>
      ${body ? `<p>${escapeHtml(body)}</p>` : ""}
      ${sections.map((section) => `
        <article>
          <strong>${escapeHtml(section.title || "小结")}</strong>
          <p>${escapeHtml(section.body || section.summary || "")}</p>
        </article>
      `).join("")}
    </section>
  `;
}

function renderAgentComicBookArtifact(artifact) {
  const content = artifact.content || {};
  const pages = Array.isArray(artifact.pages) ? artifact.pages.map(normalizeAgentComicPage) : [];
  const initialIndex = pages.findIndex((page) => page.status === "completed" && page.image_url);
  const activeIndex = initialIndex >= 0 ? initialIndex : 0;
  return `
    <section class="agent-comic-book" data-agent-comic data-agent-artifact-id="${escapeHtml(artifact.artifact_id || "")}" data-active-page="${activeIndex}">
      <div class="agent-comic-header">
        <div>
          <h3>${escapeHtml(artifact.title || "关系故事漫画书")}</h3>
          <p>${escapeHtml(`${content.completed_pages ?? pages.filter((page) => page.status === "completed").length}/${content.page_count ?? pages.length} 页已完成`)}</p>
        </div>
        <span class="badge">${escapeHtml(artifact.status || "completed")}</span>
      </div>
      ${pages.length ? `
        <div class="agent-comic-reader">
          <div class="agent-comic-main">
            ${pages.map((page, index) => {
              const imageUrl = agentImageUrlFromItem(page);
              return `
                <article class="agent-comic-page ${page.status === "failed" ? "failed" : ""}" data-agent-comic-page="${index}" ${index === activeIndex ? "" : "hidden"}>
                  <div class="agent-comic-page-meta">
                    <span>${escapeHtml(`第 ${page.page_no ?? index + 1} 页`)}</span>
                    <strong>${escapeHtml(page.title || "漫画页")}</strong>
                    <em>${escapeHtml(page.status || "pending")}</em>
                  </div>
                  ${imageUrl ? `<img src="${escapeHtml(imageUrl)}" alt="${escapeHtml(page.title || "漫画页")}" loading="lazy" />` : ""}
                  ${!imageUrl ? `<div class="agent-comic-placeholder">${escapeHtml(page.status === "failed" ? "这一页生成失败" : "等待生成图片")}</div>` : ""}
                  ${page.caption ? `<p>${escapeHtml(page.caption)}</p>` : ""}
                  ${page.error ? `<p class="text-neon-red">${escapeHtml(page.error)}</p>` : ""}
                  ${page.status === "failed" ? `<div class="agent-comic-page-actions"><button type="button" class="agent-comic-retry" data-agent-comic-retry="${escapeHtml(String(page.page_no ?? index + 1))}">重试本页</button></div>` : ""}
                </article>
              `;
            }).join("")}
          </div>
          <div class="agent-comic-controls">
            <button type="button" class="agent-comic-nav" data-agent-comic-prev ${activeIndex <= 0 ? "disabled" : ""}>上一页</button>
            <span data-agent-comic-counter>${escapeHtml(`${activeIndex + 1} / ${pages.length}`)}</span>
            <button type="button" class="agent-comic-nav" data-agent-comic-next ${activeIndex >= pages.length - 1 ? "disabled" : ""}>下一页</button>
          </div>
          <div class="agent-comic-thumbs" role="tablist" aria-label="漫画页缩略图">
            ${pages.map((page, index) => {
              const imageUrl = agentImageUrlFromItem(page);
              return `
                <button type="button" class="agent-comic-thumb ${index === activeIndex ? "active" : ""} ${page.status === "failed" ? "failed" : ""}" data-agent-comic-thumb="${index}" aria-selected="${index === activeIndex}">
                  ${imageUrl ? `<img src="${escapeHtml(imageUrl)}" alt="" loading="lazy" />` : `<span>${escapeHtml(page.status === "failed" ? "失败" : "等待")}</span>`}
                  <em>${escapeHtml(String(page.page_no ?? index + 1))}</em>
                </button>
              `;
            }).join("")}
          </div>
        </div>
      ` : `
        <div class="agent-comic-empty">漫画书没有可显示的页面。</div>
      `}
      <div class="agent-comic-page-list">
        ${pages.map((page, index) => `
          <article class="agent-comic-page-list-item ${page.status === "failed" ? "failed" : ""}">
            <div class="agent-comic-page-meta">
              <span>${escapeHtml(`第 ${page.page_no ?? index + 1} 页`)}</span>
              <strong>${escapeHtml(page.title || "漫画页")}</strong>
              <em>${escapeHtml(page.status || "pending")}</em>
            </div>
            ${page.caption ? `<p>${escapeHtml(page.caption)}</p>` : ""}
            ${page.error ? `<p class="text-neon-red">${escapeHtml(page.error)}</p>` : ""}
            ${page.status === "failed" ? `<div class="agent-comic-page-actions"><button type="button" class="agent-comic-retry" data-agent-comic-retry="${escapeHtml(String(page.page_no ?? index + 1))}">重试本页</button></div>` : ""}
          </article>
        `).join("")}
      </div>
    </section>
  `;
}

function handleAgentComicClick(event) {
  const comic = event.target.closest("[data-agent-comic]");
  if (!comic || !els.agentResult?.contains(comic)) return;
  const pages = Array.from(comic.querySelectorAll("[data-agent-comic-page]"));
  if (!pages.length) return;
  const current = Number(comic.dataset.activePage || 0);
  const thumb = event.target.closest("[data-agent-comic-thumb]");
  const next = event.target.closest("[data-agent-comic-next]");
  const prev = event.target.closest("[data-agent-comic-prev]");
  const retry = event.target.closest("[data-agent-comic-retry]");
  let target = current;
  if (retry) {
    event.preventDefault();
    retryAgentComicPage(comic, retry).catch((error) => {
      const page = retry.closest(".agent-comic-page, .agent-comic-page-list-item");
      page?.insertAdjacentHTML("beforeend", `<p class="text-neon-red">${escapeHtml(`重试失败：${error.message}`)}</p>`);
    });
    return;
  }
  if (thumb) {
    target = Number(thumb.dataset.agentComicThumb || current);
  } else if (next) {
    target = current + 1;
  } else if (prev) {
    target = current - 1;
  } else {
    return;
  }
  event.preventDefault();
  setAgentComicPage(comic, target);
}

function setAgentComicPage(comic, pageIndex) {
  const pages = Array.from(comic.querySelectorAll("[data-agent-comic-page]"));
  if (!pages.length) return;
  const index = Math.max(0, Math.min(pages.length - 1, Number(pageIndex) || 0));
  comic.dataset.activePage = String(index);
  pages.forEach((page, pageNo) => {
    page.toggleAttribute("hidden", pageNo !== index);
  });
  comic.querySelectorAll("[data-agent-comic-thumb]").forEach((thumb) => {
    const selected = Number(thumb.dataset.agentComicThumb || 0) === index;
    thumb.classList.toggle("active", selected);
    thumb.setAttribute("aria-selected", String(selected));
  });
  const counter = comic.querySelector("[data-agent-comic-counter]");
  if (counter) counter.textContent = `${index + 1} / ${pages.length}`;
  const prev = comic.querySelector("[data-agent-comic-prev]");
  const next = comic.querySelector("[data-agent-comic-next]");
  if (prev) prev.disabled = index <= 0;
  if (next) next.disabled = index >= pages.length - 1;
}

function renderAgentSlideDeckArtifact(artifact) {
  const content = artifact.content || {};
  const pages = Array.isArray(artifact.pages) ? artifact.pages : [];
  return `
    <section class="agent-slide-deck" data-agent-slide-deck data-active-slide="0">
      <div class="agent-comic-header">
        <div>
          <h3>${escapeHtml(artifact.title || "关系洞察幻灯片")}</h3>
          <p>${escapeHtml(`${content.page_count ?? pages.length} 页 · ${content.style || "concise_report"}`)}</p>
        </div>
        <span class="badge">${escapeHtml(artifact.status || "completed")}</span>
      </div>
      ${pages.length ? `
        <div class="agent-slide-reader">
          <div class="agent-slide-main">
            ${pages.map((page, index) => {
              const metadata = page.metadata || {};
              const bullets = Array.isArray(metadata.bullets) ? metadata.bullets : [];
              return `
                <article class="agent-slide-page" data-agent-slide-page="${index}" ${index === 0 ? "" : "hidden"}>
                  <span>${escapeHtml(`Slide ${page.page_no ?? index + 1}`)}</span>
                  <h4>${escapeHtml(page.title || "幻灯片")}</h4>
                  <ul>
                    ${bullets.map((bullet) => `<li>${escapeHtml(bullet)}</li>`).join("") || `<li>${escapeHtml(page.caption || "暂无要点")}</li>`}
                  </ul>
                  ${metadata.speaker_notes ? `<p>${escapeHtml(metadata.speaker_notes)}</p>` : ""}
                </article>
              `;
            }).join("")}
          </div>
          <div class="agent-comic-controls">
            <button type="button" class="agent-comic-nav" data-agent-slide-prev disabled>上一页</button>
            <span data-agent-slide-counter>${escapeHtml(`1 / ${pages.length}`)}</span>
            <button type="button" class="agent-comic-nav" data-agent-slide-next ${pages.length <= 1 ? "disabled" : ""}>下一页</button>
          </div>
          <div class="agent-slide-thumbs" role="tablist" aria-label="幻灯片缩略页">
            ${pages.map((page, index) => `
              <button type="button" class="agent-slide-thumb ${index === 0 ? "active" : ""}" data-agent-slide-thumb="${index}" aria-selected="${index === 0}">
                <span>${escapeHtml(String(page.page_no ?? index + 1))}</span>
                <strong>${escapeHtml(page.title || "幻灯片")}</strong>
              </button>
            `).join("")}
          </div>
        </div>
      ` : `<div class="agent-comic-empty">幻灯片没有可显示的页面。</div>`}
    </section>
  `;
}

function handleAgentSlideClick(event) {
  const deck = event.target.closest("[data-agent-slide-deck]");
  if (!deck || !els.agentResult?.contains(deck)) return;
  const pages = Array.from(deck.querySelectorAll("[data-agent-slide-page]"));
  if (!pages.length) return;
  const current = Number(deck.dataset.activeSlide || 0);
  const thumb = event.target.closest("[data-agent-slide-thumb]");
  const next = event.target.closest("[data-agent-slide-next]");
  const prev = event.target.closest("[data-agent-slide-prev]");
  let target = current;
  if (thumb) {
    target = Number(thumb.dataset.agentSlideThumb || current);
  } else if (next) {
    target = current + 1;
  } else if (prev) {
    target = current - 1;
  } else {
    return;
  }
  event.preventDefault();
  setAgentSlidePage(deck, target);
}

function setAgentSlidePage(deck, slideIndex) {
  const pages = Array.from(deck.querySelectorAll("[data-agent-slide-page]"));
  if (!pages.length) return;
  const index = Math.max(0, Math.min(pages.length - 1, Number(slideIndex) || 0));
  deck.dataset.activeSlide = String(index);
  pages.forEach((page, pageNo) => {
    page.toggleAttribute("hidden", pageNo !== index);
  });
  deck.querySelectorAll("[data-agent-slide-thumb]").forEach((thumb) => {
    const selected = Number(thumb.dataset.agentSlideThumb || 0) === index;
    thumb.classList.toggle("active", selected);
    thumb.setAttribute("aria-selected", String(selected));
  });
  const counter = deck.querySelector("[data-agent-slide-counter]");
  if (counter) counter.textContent = `${index + 1} / ${pages.length}`;
  const prev = deck.querySelector("[data-agent-slide-prev]");
  const next = deck.querySelector("[data-agent-slide-next]");
  if (prev) prev.disabled = index <= 0;
  if (next) next.disabled = index >= pages.length - 1;
}

async function retryAgentComicPage(comic, button) {
  const artifactId = comic.dataset.agentArtifactId || "";
  const pageNo = button.dataset.agentComicRetry || "";
  if (!artifactId || !pageNo) {
    throw new Error("缺少漫画 artifact 或页码");
  }
  button.disabled = true;
  button.textContent = "重试中...";
  const payload = await postJson(
    `/api/agent/artifacts/${encodeURIComponent(artifactId)}/comic-pages/${encodeURIComponent(pageNo)}/retry`,
    {},
  );
  const artifact = payload.artifact || payload.display?.artifact;
  if (!artifact) {
    throw new Error("后端没有返回更新后的漫画书");
  }
  const currentIndex = Number(comic.dataset.activePage || 0);
  const wrapper = document.createElement("div");
  wrapper.innerHTML = renderAgentComicBookArtifact(normalizeAgentArtifact(artifact));
  const replacement = wrapper.firstElementChild;
  if (!replacement) {
    throw new Error("漫画书重新渲染失败");
  }
  comic.replaceWith(replacement);
  setAgentComicPage(replacement, currentIndex);
}

function renderAgentUnsupportedArtifact(artifact) {
  return `
    <section class="agent-workspace-note compact">
      <div class="row-title">
        <span>${escapeHtml(artifact.title || "后续产物")}</span>
        <span class="badge">${escapeHtml(artifact.artifact_type)}</span>
      </div>
      <p>这个产物类型已经进入协议，但当前工作区还没有启用对应阅读器。</p>
    </section>
  `;
}

function activityIconLabel(item = {}) {
  if (item.type === "routing") return "路由";
  if (item.type === "tool_call") return "调用";
  if (item.type === "tool_result") return item.success === false ? "失败" : "完成";
  if (item.type === "progress") return item.status === "completed" ? "完成" : item.status === "failed" ? "失败" : "进行";
  if (item.type === "artifact") return "产物";
  if (item.type === "error") return "异常";
  return "运行";
}

function renderAgentActivityDetail(item = {}) {
  const parts = [];
  if (item.tool) parts.push(`tool: ${item.tool}`);
  if (item.artifact_type) parts.push(`artifact: ${item.artifact_type}`);
  if (item.artifact_count) parts.push(`产物数: ${item.artifact_count}`);
  if (item.provider) parts.push(`provider: ${item.provider}`);
  if (item.model) parts.push(`model: ${item.model}`);
  if (item.fallback_from_provider) parts.push(`fallback: ${item.fallback_from_provider} -> ${item.provider || "当前 provider"}`);
  if (item.selected_tool) parts.push(`选择: ${item.selected_tool}`);
  if (item.route) parts.push(`路由: ${item.route}`);
  if (item.retrieval_mode) parts.push(`检索: ${item.retrieval_mode}`);
  if (Number.isFinite(Number(item.matched_chunks))) parts.push(`命中: ${item.matched_chunks}`);
  if (Number.isFinite(Number(item.page_no)) && Number.isFinite(Number(item.page_count))) parts.push(`页: ${item.page_no}/${item.page_count}`);
  if (item.source) parts.push(`source: ${item.source}`);
  if (item.download_error) parts.push(`下载: ${item.download_error}`);
  if (item.error) parts.push(`错误: ${item.error}`);
  return parts.length ? `<p>${escapeHtml(parts.join(" · "))}</p>` : "";
}

function renderAgentActivityTime(item = {}) {
  const chips = [];
  const elapsedSeconds = Number(item.elapsed_seconds);
  const durationSeconds = Number(item.duration_seconds);
  const elapsed = formatDuration(elapsedSeconds);
  const duration = formatDuration(durationSeconds);
  const sameTiming = Number.isFinite(elapsedSeconds)
    && Number.isFinite(durationSeconds)
    && Math.abs(elapsedSeconds - durationSeconds) < 0.05;
  if (elapsed && !sameTiming) chips.push(`+${elapsed}`);
  if (duration) chips.push(`耗时 ${duration}`);
  return chips.length ? ` <small class="agent-activity-time">${escapeHtml(chips.join(" · "))}</small>` : "";
}

function renderAgentGeneratedImages(images) {
  return `
    <section class="agent-generated-images">
      ${images.map((image) => `
        <figure class="agent-generated-image">
          <img src="${escapeHtml(image.image_url || image.url || "")}" alt="Agent 生成图片" loading="lazy" />
          <figcaption>
            <span>${escapeHtml(image.model || "image model")}</span>
            <a href="${escapeHtml(image.image_url || image.url || "#")}" target="_blank" rel="noopener">打开原图</a>
          </figcaption>
        </figure>
      `).join("")}
    </section>
  `;
}

function renderAgentContextBody(payload, safety = payload.safety || {}) {
  const artifacts = normalizeAgentArtifacts(payload);
  const tableCharts = agentArtifactCharts(artifacts).filter((chart) => chart?.kind === "table");
  const evidence = agentArtifactEvidence(artifacts, payload);
  const evidenceRows = evidence.length
    ? evidence.slice(0, 5).map((item) => `
      <p><strong>#${item.session_id ?? "--"} ${escapeHtml(item.chunk_type || "证据")}</strong> ${escapeHtml((item.text || "").slice(0, 180))}</p>
    `).join("")
    : `<p style="color:var(--text-muted)">本轮没有命中的脱敏证据片段。</p>`;

  return `
    <div class="chips">
      ${(payload.tools_used || []).map((tool) => chip(`工具: ${tool}`)).join("")}
      ${chip(`私有数据访问: ${safety.raw_data_access ? "是" : "否"}`)}
      ${chip(`云端调用: ${safety.cloud_api_used ? "是" : "否"}`)}
      ${chip(`sessions: ${payload.evidence_summary?.matched_sessions ?? 0}`)}
      ${payload.run_id ? chip(`RunID: ${payload.run_id.slice(0, 10)}...`) : ""}
    </div>
    ${tableCharts.map(renderAgentTable).join("")}
    <div class="pk-evidence">
      <div class="agent-context-label">用到的脱敏上下文</div>
      ${evidenceRows}
    </div>
  `;
}

function renderAgentChart(chart) {
  if (chart.kind === "multi_line") return renderAgentMultiLineChart(chart);
  if (chart.kind === "timeline") return renderAgentTimeline(chart);
  if (chart.kind === "table") return renderAgentTable(chart);
  if (chart.kind === "stacked_bar") return renderAgentStackedBar(chart);
  const points = chart.points || [];
  const stats = chart.stats || {};
  return `
    <section class="agent-chart" style="margin-bottom:1rem;">
      <div class="row-title">
        <span>${escapeHtml(chart.title || "学术图表")}</span>
        <span class="badge" style="font-size:0.7rem; color:var(--neon-blue);">${escapeHtml(chart.bucket || "")}</span>
      </div>
      ${Object.keys(stats).length ? renderAgentChartStats(stats) : ""}
      ${chart.kind === "line" ? renderSparkline([{ label: chart.label || chart.title || chart.metric || "指数", points }]) : renderAgentBars(points, chart)}
      <div class="row-text" style="font-size: 0.72rem; margin-top:6px; color:var(--text-muted);">${escapeHtml(chart.note || `包含 ${points.length} 组时序数据点`)}</div>
    </section>
  `;
}

function renderAgentMessages() {
  els.agentMessages.innerHTML = state.agentMessages.map((message) => `
    <article class="agent-message ${message.role === "assistant" ? "assistant" : "user"}">
      <div class="agent-avatar ${message.role === "assistant" ? "av-bot" : ""}"></div>
      <div class="message-bubble">
        <div class="agent-message-text markdown-body">${renderMarkdown(message.content || "")}</div>
        ${Array.isArray(message.attachments) && message.attachments.length ? renderMessageAttachments(message.attachments) : ""}
      </div>
    </article>
  `).join("");
  els.agentMessages.scrollTop = els.agentMessages.scrollHeight;
}

function renderMessageAttachments(attachments) {
  return `
    <div class="message-attachments">
      ${attachments.map((item) => {
        const stateText = item.error ? "未发送原图" : item.readable ? "可识别" : "";
        const label = `${item.name || "图片附件"}${stateText ? ` · ${stateText}` : ""}`;
        return `<span title="${escapeHtml(item.error || "")}">${escapeHtml(label)}</span>`;
      }).join("")}
    </div>
  `;
}

function renderAgentMultiLineChart(chart) {
  const series = chart.series || [];
  return `
    <section class="agent-chart" style="margin-bottom:1rem;">
      <div class="row-title">
        <span>${escapeHtml(chart.title || "多度量并列拟合曲线")}</span>
        <span class="badge" style="font-size:0.7rem; color:var(--neon-blue);">${escapeHtml(chart.bucket || "")}</span>
      </div>
      <div class="agent-series">
        ${series.map((item) => {
          const last = (item.points || []).at(-1);
          return `<div><strong>${escapeHtml(item.label || item.metric)}</strong><span>${fmt(last?.value)}</span></div>`;
        }).join("")}
      </div>
      ${renderSparkline(series)}
    </section>
  `;
}

function renderAgentChartStats(stats) {
  const items = [
    ["均值", stats.average],
    ["变化", stats.delta],
    ["最高", stats.max],
    ["最低", stats.min],
  ].filter((item) => item[1] !== undefined && item[1] !== null);
  if (!items.length) return "";
  return `
    <div class="agent-chart-stats">
      ${items.map(([label, value]) => `<span><strong>${escapeHtml(label)}</strong>${escapeHtml(fmt(value))}</span>`).join("")}
    </div>
  `;
}

function renderAgentStackedBar(chart) {
  const points = chart.points || [];
  const categories = chart.categories || [];
  const sample = points.slice(-8);
  return `
    <section class="agent-chart" style="margin-bottom:1rem;">
      <div class="row-title">
        <span>${escapeHtml(chart.title || "特征成分堆叠演化图")}</span>
        <span class="badge" style="font-size:0.7rem; color:var(--neon-blue);">${escapeHtml(chart.bucket || "")}</span>
      </div>
      <div class="agent-bars stacked">
        ${sample.map((point) => {
          const total = categories.reduce((sum, key) => sum + Number(point[key] || 0), 0) || 1;
          return `<div class="agent-bar stacked-bar" title="${escapeHtml(point.x)}">
            <span>${categories.map((key, index) => `<i style="--part:${Math.max(3, (Number(point[key] || 0) / total) * 100)}%;--color:${chartColor(index)}"></i>`).join("")}</span>
            <small>${escapeHtml(String(point.x).slice(-5))}</small>
          </div>`;
        }).join("")}
      </div>
      <div class="chips" style="margin-top:6px; justify-content:center;">${categories.map((key) => chip(key)).join("")}</div>
    </section>
  `;
}

function renderAgentTimeline(chart) {
  const points = chart.points || [];
  return `
    <section class="agent-chart" style="margin-bottom:1rem;">
      <div class="row-title" style="margin-bottom:0.75rem;">
        <span>${escapeHtml(chart.title || "事件关键回溯里程碑时间线")}</span>
        <span class="badge" style="font-size:0.7rem; color:var(--neon-blue);">${points.length} 处特里</span>
      </div>
      <div class="agent-timeline">
        ${points.map((point) => `
          <article>
            <time>${escapeHtml(formatDate(point.x))}</time>
            <strong>${escapeHtml(point.title || "冲突发现")}</strong>
            <p>${escapeHtml(point.summary || "未添加备注说明")}</p>
          </article>
        `).join("")}
      </div>
    </section>
  `;
}

function renderAgentTable(chart) {
  const rows = chart.rows || [];
  return `
    <section class="agent-chart" style="margin-bottom:1rem;">
      <div class="row-title" style="margin-bottom:0.75rem;">
        <span>${escapeHtml(chart.title || "脱敏证据对照表")}</span>
        <span class="badge">${rows.length} 条</span>
      </div>
      <div class="agent-table" style="max-height: 250px; overflow-y:auto; padding-right:4px;">
        ${rows.map((row) => `
          <article>
            <strong>会话 #${escapeHtml(row.session_id ?? "--")} 【${escapeHtml(row.chunk_type || "证据片段")}】</strong>
            <p style="white-space: pre-wrap; font-size: 0.78rem; word-break: break-all; color:#fff;">${escapeHtml(row.text || "")}</p>
          </article>
        `).join("")}
      </div>
    </section>
  `;
}

function chartColor(index) {
  return ["#3db8da", "#da5d59", "#fad155", "#82a0b1", "#9b4d5d", "#5b6f95"][index % 6];
}

function renderAgentBars(points, chart = {}) {
  const sample = points.slice(-10);
  const maxValue = Math.max(1, ...sample.map((point) => Number(point.value) || 0));
  return `
    <div class="agent-bars${chart.metric ? " metric-bars" : ""}">
      ${sample.map((point) => {
        const height = Math.max(4, Math.min(100, ((Number(point.value) || 0) / maxValue) * 100));
        return `<div class="agent-bar" title="${escapeHtml(point.x)}: ${fmt(point.value)}"><span style="--bar: ${height}%"></span><small>${escapeHtml(String(point.x).slice(-5))}</small></div>`;
      }).join("")}
    </div>
  `;
}

function renderSparkline(series) {
  const width = 720;
  const height = 320;
  const pad = { left: 44, right: 22, top: 26, bottom: 42 };
  const allPoints = series.flatMap((item) => item.points || []);
  if (!allPoints.length) {
    return `<div class="agent-plot empty">图表数据缺页</div>`;
  }
  const labels = [...new Set(allPoints.map((point) => String(point.x)))].sort();
  const xIndex = new Map(labels.map((label, index) => [label, index]));
  const values = allPoints.map((point) => Number(point.value)).filter((value) => Number.isFinite(value));
  const minValue = 0;
  const maxRaw = Math.max(100, ...values);
  const maxValue = maxRaw <= 100 ? 100 : Math.ceil(maxRaw / 10) * 10;
  const valueSpan = Math.max(1, maxValue - minValue);
  const innerW = width - pad.left - pad.right;
  const innerH = height - pad.top - pad.bottom;
  const pointX = (label) => pad.left + (innerW * (xIndex.get(String(label)) || 0)) / Math.max(1, labels.length - 1);
  const pointY = (value) => pad.top + innerH - (innerH * (Number(value) - minValue)) / valueSpan;

  const paths = series.map((item, index) => {
    const points = (item.points || []).filter((point) => Number.isFinite(Number(point.value)));
    if (!points.length) return "";
    const color = chartColor(index);
    const d = points.map((point, pointIndex) => {
      const command = pointIndex === 0 ? "M" : "L";
      return `${command}${pointX(point.x).toFixed(1)},${pointY(point.value).toFixed(1)}`;
    }).join(" ");
    const areaD = `${d} L${pointX(points.at(-1).x).toFixed(1)},${(height - pad.bottom).toFixed(1)} L${pointX(points[0].x).toFixed(1)},${(height - pad.bottom).toFixed(1)} Z`;
    return `
      ${index === 0 ? `<path d="${areaD}" fill="${color}" opacity="0.1" />` : ""}
      <path d="${d}" fill="none" stroke="${color}" stroke-width="${index === 0 ? "3.2" : "2.4"}" stroke-linecap="round" stroke-linejoin="round" class="agent-line-glow" />
      ${points.slice(-2).map((point) => `<circle cx="${pointX(point.x).toFixed(1)}" cy="${pointY(point.value).toFixed(1)}" r="${index === 0 ? "4.8" : "4"}" fill="${color}" stroke="#040910" stroke-width="1.5" />`).join("")}
    `;
  }).join("");

  const tickLabels = labels.length <= 4 ? labels : [labels[0], labels[Math.floor(labels.length / 3)], labels[Math.floor((labels.length * 2) / 3)], labels.at(-1)];
  const yTicks = maxValue === 100
    ? [0, 25, 50, 75, 100]
    : Array.from({ length: 5 }, (_, index) => Math.round((maxValue * index) / 4));
  return `
    <div class="agent-plot agent-overview-plot">
      <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Agent Plot">
        <rect x="0" y="0" width="${width}" height="${height}" rx="10" class="agent-plot-bg" />
        <line x1="${pad.left}" y1="${pad.top}" x2="${pad.left}" y2="${height - pad.bottom}" class="axis" />
        <line x1="${pad.left}" y1="${height - pad.bottom}" x2="${width - pad.right}" y2="${height - pad.bottom}" class="axis" />
        ${yTicks.map((value) => `<line x1="${pad.left}" y1="${pointY(value).toFixed(1)}" x2="${width - pad.right}" y2="${pointY(value).toFixed(1)}" class="gridline" /><text x="8" y="${(pointY(value) + 4).toFixed(1)}">${value}</text>`).join("")}
        ${paths}
        ${tickLabels.map((label) => `<text x="${Math.max(12, Math.min(width - 70, pointX(label) - 22)).toFixed(1)}" y="${height - 8}">${escapeHtml(String(label).slice(-10))}</text>`).join("")}
      </svg>
      <div class="agent-legend">
        ${series.map((item, index) => `<span><i style="--legend-color:${chartColor(index)}"></i>${escapeHtml(item.label || item.metric || "指数")}</span>`).join("")}
      </div>
    </div>
  `;
}

async function openSystemStatus() {
  els.systemStatusBody.innerHTML = `<div class="empty">加载系统指标中...</div>`;
  els.systemStatusDialog.showModal();
  try {
    const payload = await fetchJson("/api/system/status");
    els.systemStatusBody.innerHTML = renderSystemStatus(payload);
  } catch (error) {
    els.systemStatusBody.innerHTML = `<div class="empty text-neon-red">获取系统指标失败：${escapeHtml(error.message)}</div>`;
  }
}

function renderSystemStatus(payload) {
  const files = payload.files || {};
  const models = payload.models || {};
  const runs = payload.runs || {};
  const relationshipProfile = payload.relationship_profile || payload.summary?.relationship_profile || profile();
  const dataState = Object.values(files).every((info) => info?.exists)
    ? "数据已挂载"
    : "部分文件缺失";
  return `
    <section class="status-section">
      <h3>系统状态</h3>
      <div class="status-grid">
        ${statusItem("当前关系分支", relationshipProfile.relationship_label || relationshipProfile.relationship_type || "关系分支")}
        ${statusItem("会话累积", payload.summary?.session_count)}
        ${statusItem("性格特质", payload.summary?.merged_events)}
        ${statusItem("诊断批次", payload.summary?.fast_batches)}
        ${statusItem("Agent 检索谱", runs.agent_runs)}
        ${statusItem("PK 记录", runs.pk_sessions)}
        ${statusItem("对象数据", dataState)}
      </div>
    </section>
    <section class="status-section">
      <h3>挂载人工智能大模型</h3>
      <div class="status-grid">
        ${statusItem("统一文本模型", `${models.text_provider || "Local-LLM"} - ${models.text_model || "默认模型"}`)}
        ${statusItem("图片生成模型", `${models.image_provider || "Local-LLM"} - ${models.image_model || "gpt-image-2-official"}`)}
        ${statusItem("高维表征 (Embed)", models.embedding_model || "LAN text-embedding-v1")}
      </div>
    </section>
    <section class="status-section">
      <h3>核心数据安全挂靠</h3>
      <div class="status-files">
        ${Object.entries(files).map(([key, info]) => `
          <article>
            <strong>${escapeHtml(key)}</strong>
            <span style="color: ${info.exists ? "#32cd32" : "var(--neon-red)"}">${info.exists ? "安全承载" : "断连缺失"} · ${formatFileSize(info.size_bytes)}</span>
            <p>${escapeHtml(info.path || "读取中")}</p>
          </article>
        `).join("")}
      </div>
    </section>
    <section class="status-section">
      <h3>网络同传指南</h3>
      <p class="row-text" style="font-size:0.78rem;">本机或可信局域网访问。手机和电脑在同一 Wi-Fi 时，可访问电脑局域网 IP 的服务端口查看 dashboard。</p>
    </section>
  `;
}

function statusItem(label, value) {
  return `<div><span>${escapeHtml(label)}</span><strong>${escapeHtml(value ?? "--")}</strong></div>`;
}

function formatFileSize(value) {
  const size = Number(value);
  if (!Number.isFinite(size)) return "--";
  if (size > 1024 * 1024) return `${(size / 1024 / 1024).toFixed(1)} M`;
  if (size > 1024) return `${(size / 1024).toFixed(1)} K`;
  return `${size} B`;
}

async function loadAgentRuns() {
  try {
    const payload = await fetchJson("/api/agent/runs?limit=50");
    const runs = payload.runs || [];
    state.agentRuns = runs;
    const current = state.agentRunId || els.agentRunSelect.value;
    els.agentRunSelect.innerHTML = `<option value="">历史分析记录</option>` + runs.map((run) => {
      const label = agentHistoryLabel(run);
      return `<option value="${escapeHtml(String(run.run_id || ""))}">${escapeHtml(label)}</option>`;
    }).join("");
    els.agentRunSelect.value = runs.some((run) => String(run.run_id || "") === current) ? current : "";
    updateHistoryLabel(els.agentRunSelect, els.agentHistoryLabel, "载入历史剖析 Run");
    renderAgentHistoryMenu();
  } catch (e) {
    console.error("Failed to load agent runs background logs:", e);
  }
}

async function loadSelectedAgentRun() {
  const runId = els.agentRunSelect.value;
  if (!runId) return;
  state.agentWorkspaceItems = [];
  state.agentWorkspaceContextOpen = new Set();
  renderAgentWorkspace(`<div class="empty">载入历史推理中...</div>`);
  try {
    const record = await fetchJson(`/api/agent/runs/${encodeURIComponent(runId)}`);
    state.agentRunId = record.run_id || runId;
    state.agentMessages = record.messages || [];
    els.agentRunSelect.value = state.agentRunId;
    updateHistoryLabel(els.agentRunSelect, els.agentHistoryLabel, "载入历史剖析 Run");
    renderAgentHistoryMenu();
    renderAgentMessages();
    replaceAgentWorkspaceWith(record);
    showPage("agent");
  } catch (error) {
    renderAgentWorkspace(`<div class="empty text-neon-red">拉取历史异常：${escapeHtml(error.message)}</div>`);
  }
}

async function deleteAgentRun(runId) {
  if (!runId) return;
  if (!window.confirm("删除这条 Agent 历史记录？")) return;
  try {
    await deleteJson(`/api/agent/runs/${encodeURIComponent(runId)}`);
    if (state.agentRunId === runId) {
      newAgentChat();
    }
    if (els.agentRunSelect.value === runId) {
      els.agentRunSelect.value = "";
      updateHistoryLabel(els.agentRunSelect, els.agentHistoryLabel, "载入历史剖析 Run");
    }
    await loadAgentRuns();
  } catch (error) {
    setAgentWorkspaceActive(true);
    els.agentResult.insertAdjacentHTML("afterbegin", `<div class="empty text-neon-red">删除 Agent 记录失败：${escapeHtml(error.message)}</div>`);
  }
}

function newAgentChat() {
  state.agentRunId = null;
  state.agentMessages = [];
  renderAgentMessages();
  els.agentInput.value = "";
  clearAttachments("agent");
  clearAgentWorkspace();
  els.agentRunSelect.value = "";
  updateHistoryLabel(els.agentRunSelect, els.agentHistoryLabel, "载入历史剖析 Run");
  renderAgentHistoryMenu();
}

function drawTrend() {
  const points = state.trendPoints || [];
  const label = state.trendLabel || "";
  const canvas = els.trendCanvas;
  if (!canvas) return;
  const ratio = window.devicePixelRatio || 1;
  const rect = canvas.getBoundingClientRect();
  canvas.width = Math.max(600, Math.floor(rect.width * ratio));
  canvas.height = Math.floor(320 * ratio);
  const ctx = canvas.getContext("2d");
  ctx.scale(ratio, ratio);
  const width = rect.width;
  const height = 320;
  ctx.clearRect(0, 0, width, height);

  const pad = { left: 44, right: 18, top: 22, bottom: 32 };
  const innerW = width - pad.left - pad.right;
  const innerH = height - pad.top - pad.bottom;

  // Custom transparent slate gridlines
  ctx.strokeStyle = "rgba(255, 255, 255, 0.08)";
  ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i += 1) {
    const y = pad.top + (innerH * i) / 4;
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(width - pad.right, y);
    ctx.stroke();
    ctx.fillStyle = "#94a3b8";
    ctx.font = "11px monospace";
    ctx.fillText(String(100 - i * 25), 10, y + 4);
  }

  ctx.fillStyle = "#ffffff";
  ctx.font = "500 13px sans-serif";
  ctx.fillText(label, pad.left, 16);

  if (!points.length) {
    ctx.fillStyle = "#64748b";
    ctx.fillText("暂无走势数据可用", width / 2 - 40, height / 2);
    return;
  }
  const xValues = points.map((point) => Number(point.x)).filter((value) => Number.isFinite(value));
  const minX = Math.min(...xValues);
  const maxX = Math.max(...xValues);
  const xSpan = Math.max(1, maxX - minX);

  const isCold = label.includes("冷淡");

  // Base line drawing with soft drop shadow glow
  ctx.strokeStyle = isCold ? "#f43f5e" : "#38bdf8";
  ctx.lineWidth = 2.4;
  ctx.shadowColor = isCold ? "rgba(244, 63, 94, 0.3)" : "rgba(56, 189, 248, 0.3)";
  ctx.shadowBlur = 8;

  ctx.beginPath();
  const plotted = points.map((point) => {
    const x = pad.left + (innerW * (Number(point.x) - minX)) / xSpan;
    const y = pad.top + innerH - (innerH * Number(point.value || 0)) / 100;
    return { point, x, y };
  });
  plotted.forEach(({ x, y }, index) => {
    if (index === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.stroke();

  // Reset shadow for grids and text
  ctx.shadowBlur = 0;

  ctx.fillStyle = "#94a3b8";
  ctx.font = "10px monospace";
  const tickCount = Math.min(5, points.length);
  for (let index = 0; index < tickCount; index += 1) {
    const ratio = tickCount === 1 ? 0 : index / (tickCount - 1);
    const timestamp = minX + xSpan * ratio;
    const x = pad.left + innerW * ratio;
    ctx.fillText(formatAxisDate(timestamp), Math.max(0, Math.min(width - 54, x - 24)), height - 10);
  }

  if (state.trendHover !== null) {
    const nearest = nearestTrendPoint(state.trendHover.x, plotted);
    if (nearest) {
      ctx.save();
      ctx.setLineDash([3, 3]);
      ctx.strokeStyle = "rgba(255,255,255,0.25)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(nearest.x, pad.top);
      ctx.lineTo(nearest.x, height - pad.bottom);
      ctx.stroke();
      ctx.restore();

      // Node highlighting circle bubble
      ctx.fillStyle = isCold ? "#f43f5e" : "#38bdf8";
      ctx.beginPath();
      ctx.arc(nearest.x, nearest.y, 4.5, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "#fff";
      ctx.lineWidth = 1.5;
      ctx.stroke();

      showTrendTooltip(nearest, canvas);
    }
  } else {
    els.trendTooltip.classList.add("hidden");
  }
}

function nearestTrendPoint(mouseX, plotted) {
  if (!plotted.length) return null;
  return plotted.reduce((best, item) => (Math.abs(item.x - mouseX) < Math.abs(best.x - mouseX) ? item : best), plotted[0]);
}

function showTrendTooltip(nearest, canvas) {
  const rect = canvas.getBoundingClientRect();
  const point = nearest.point;
  els.trendTooltip.classList.remove("hidden");

  const showCountText = point.session_count !== undefined
    ? `交互总计: ${point.session_count} 次`
    : `对应 Session #${point.session_id}`;

  els.trendTooltip.innerHTML = `
    <strong>${escapeHtml(point.date || formatDate(Number(point.x) * 1000))}</strong>
    <span style="color:#fff;">${escapeHtml(state.trendLabel)} score: ${fmt(point.value)}</span>
    <span style="font-size:0.7rem; opacity:0.8;">${showCountText}</span>
  `;
  els.trendTooltip.style.left = `${Math.max(8, Math.min(rect.width - 150, nearest.x + 12))}px`;
  els.trendTooltip.style.top = `${Math.max(8, nearest.y - 70)}px`;
}

function renderTraitEventGraph() {
  const graph = state.graph || {};
  const minSeverity = graphSeverityThreshold(graph);
  const events = (graph.events || []).filter((event) => eventSeverity(event) >= minSeverity);
  const visibleEventIds = new Set(events.map((event) => String(event.event_id)));
  if (state.selectedEventId && !visibleEventIds.has(String(state.selectedEventId))) {
    state.selectedEventId = null;
  }
  const selectedEventId = state.selectedEventId;
  const activeLinks = (graph.links || []).filter((link) => (
    visibleEventIds.has(String(link.event_id)) && String(link.event_id) === String(selectedEventId)
  ));
  const relevanceByTrait = new Map(activeLinks.map((link) => [link.trait_id, Number(link.relevance) || 0]));

  // Highlighting columns dimmed mechanism
  const spaceBoard = document.querySelector(".trait-event-board");
  if (spaceBoard) {
    spaceBoard.classList.toggle("dimmed", selectedEventId !== null);
  }

  // Left Blue / Right Red traits bubbles render with specific styles
  const traitsA = graph.participant_a_traits || graph.male_traits || [];
  const traitsB = graph.participant_b_traits || graph.female_traits || [];
  const traitSignatureA = itemSignature(traitsA, ["trait_id", "label", "weight", "event_count"]);
  const traitSignatureB = itemSignature(traitsB, ["trait_id", "label", "weight", "event_count"]);

  const hasBubblesA = els.participantATraitBubbles?.dataset.signature === traitSignatureA;
  const hasBubblesB = els.participantBTraitBubbles?.dataset.signature === traitSignatureB;

  // Update or render personality trait bubbles
  if (hasBubblesA) {
    Array.from(els.participantATraitBubbles.children).forEach((el, index) => {
      const trait = traitsA[index];
      if (!trait) return;
      const relevance = relevanceByTrait.get(trait.trait_id) || 0;
      const scale = relevance ? 0.96 + relevance * 0.1 : 0.92;
      el.style.setProperty("--relevance", relevance);
      el.style.setProperty("--bubble-scale", scale);
      applyTraitBubbleVisuals(el, relevance, "participant_a");
      el.classList.toggle("lit", relevance > 0);
    });
  } else if (els.participantATraitBubbles) {
    els.participantATraitBubbles.innerHTML = renderTraitBubbles(traitsA, relevanceByTrait);
    els.participantATraitBubbles.dataset.signature = traitSignatureA;
  }

  if (hasBubblesB) {
    Array.from(els.participantBTraitBubbles.children).forEach((el, index) => {
      const trait = traitsB[index];
      if (!trait) return;
      const relevance = relevanceByTrait.get(trait.trait_id) || 0;
      const scale = relevance ? 0.96 + relevance * 0.1 : 0.92;
      el.style.setProperty("--relevance", relevance);
      el.style.setProperty("--bubble-scale", scale);
      applyTraitBubbleVisuals(el, relevance, "participant_b");
      el.classList.toggle("lit", relevance > 0);
    });
  } else if (els.participantBTraitBubbles) {
    els.participantBTraitBubbles.innerHTML = renderTraitBubbles(traitsB, relevanceByTrait);
    els.participantBTraitBubbles.dataset.signature = traitSignatureB;
  }

  // Update or render progress lists below
  const progressTraitsA = topProgressTraits(traitsA, relevanceByTrait);
  const progressTraitsB = topProgressTraits(traitsB, relevanceByTrait);
  const progressSignatureA = itemSignature(progressTraitsA, ["trait_id", "label", "weight"]);
  const progressSignatureB = itemSignature(progressTraitsB, ["trait_id", "label", "weight"]);
  const hasProgressA = els.participantATraitProgress?.dataset.signature === progressSignatureA;
  const hasProgressB = els.participantBTraitProgress?.dataset.signature === progressSignatureB;

  if (hasProgressA) {
    Array.from(els.participantATraitProgress.children).forEach((el, index) => {
      const trait = progressTraitsA[index];
      if (!trait) return;
      const relevance = relevanceByTrait.get(trait.trait_id) || 0;
      const score = relevance ? relevance * 100 : Number(trait.weight || 0);
      const isLit = relevance > 0;

      el.classList.toggle("lit", isLit);
      const valEl = el.querySelector(".trait-progress-val");
      if (valEl) {
        valEl.textContent = fmt(score);
      }
      const barEl = el.querySelector(".trait-progress-bar");
      if (barEl) {
        barEl.style.width = `${Math.max(4, Math.min(100, score))}%`;
      }
    });
  } else if (els.participantATraitProgress) {
    els.participantATraitProgress.innerHTML = renderTraitProgressBarList(progressTraitsA, relevanceByTrait, "a");
    els.participantATraitProgress.dataset.signature = progressSignatureA;
  }

  if (hasProgressB) {
    Array.from(els.participantBTraitProgress.children).forEach((el, index) => {
      const trait = progressTraitsB[index];
      if (!trait) return;
      const relevance = relevanceByTrait.get(trait.trait_id) || 0;
      const score = relevance ? relevance * 100 : Number(trait.weight || 0);
      const isLit = relevance > 0;

      el.classList.toggle("lit", isLit);
      const valEl = el.querySelector(".trait-progress-val");
      if (valEl) {
        valEl.textContent = fmt(score);
      }
      const barEl = el.querySelector(".trait-progress-bar");
      if (barEl) {
        barEl.style.width = `${Math.max(4, Math.min(100, score))}%`;
      }
    });
  } else if (els.participantBTraitProgress) {
    els.participantBTraitProgress.innerHTML = renderTraitProgressBarList(progressTraitsB, relevanceByTrait, "b");
    els.participantBTraitProgress.dataset.signature = progressSignatureB;
  }

  // Update or render center events bubbles
  const eventSignature = itemSignature(events, ["event_id", "title", "severity", "start_session_id", "end_session_id"]);
  const hasEventsObj = els.eventBubbles?.dataset.signature === eventSignature;

  if (hasEventsObj) {
    Array.from(els.eventBubbles.children).forEach((el, index) => {
      const event = events[index];
      const active = event.event_id === selectedEventId;
      el.classList.toggle("active", active);
    });
  } else if (els.eventBubbles) {
    els.eventBubbles.innerHTML = events.map((event, idx) => renderEventBubble(event, event.event_id === selectedEventId, idx)).join("");
    els.eventBubbles.dataset.signature = eventSignature;

    // Attach event bubble click events
    els.eventBubbles.querySelectorAll("[data-event-id]").forEach((bubble) => {
      bubble.addEventListener("click", () => selectEventBubble(bubble.dataset.eventId));
    });
  }

  if (!selectedEventId && events.length) {
    selectEventBubble(events[0].event_id);
  } else if (!events.length && els.eventDetailBody) {
    els.eventDetailBody.innerHTML = `<div class="empty">当前阈值下没有选中的碰撞事件。</div>`;
  }

  requestAnimationFrame(() => window.dispatchEvent(new Event("map-ocean:resize")));
}

function graphSeverityThreshold(graph) {
  const value = Number(graph?.meta?.min_event_severity ?? state.graphMinSeverity ?? els.graphSeverityFilter?.value ?? 0);
  return Number.isFinite(value) ? Math.max(0, Math.min(100, value)) : 0;
}

function eventSeverity(event) {
  const value = Number(event?.severity ?? 0);
  return Number.isFinite(value) ? value : 0;
}

function itemSignature(items, keys) {
  return JSON.stringify((items || []).map((item) => {
    const signature = {};
    keys.forEach((key) => {
      signature[key] = item?.[key] ?? null;
    });
    return signature;
  }));
}

function topProgressTraits(traits, relevanceByTrait) {
  return [...traits]
    .sort((left, right) => {
      const leftRelevance = relevanceByTrait.get(left.trait_id) || 0;
      const rightRelevance = relevanceByTrait.get(right.trait_id) || 0;
      if (rightRelevance !== leftRelevance) return rightRelevance - leftRelevance;
      return Number(right.weight || 0) - Number(left.weight || 0);
    })
    .slice(0, 5);
}

const traitBubbleVisuals = {
  idleOpacity: 1,
  litOpacity: 1,
  alpha: 0.52,
  bgAlpha: 0.42,
  coreAlpha: 0.58,
  borderAlpha: 0.58,
  sheenAlpha: 0.22,
  glowAlpha: 0.18,
  glowBlur: 10,
  fixedColorValue: 0.62,
  participantA: {
    hue: 203,
    lowSaturation: 54,
    highSaturation: 90,
    lowLight: 21,
    highLight: 52,
  },
  participantB: {
    hue: 348,
    lowSaturation: 56,
    highSaturation: 88,
    lowLight: 22,
    highLight: 50,
  },
};

function clampUnit(value) {
  return Math.max(0, Math.min(1, Number(value) || 0));
}

function mixNumber(low, high, value) {
  return low + (high - low) * value;
}

function cssPercent(value) {
  return `${value.toFixed(1)}%`;
}

function traitBubbleVisualVars(relevance, side = "participant_a") {
  const value = clampUnit(relevance);
  const colorValue = traitBubbleVisuals.fixedColorValue;
  const palette = side === "participant_b" ? traitBubbleVisuals.participantB : traitBubbleVisuals.participantA;
  const saturation = mixNumber(palette.lowSaturation, palette.highSaturation, colorValue);
  const light = mixNumber(palette.lowLight, palette.highLight, colorValue);
  const topLight = Math.min(65, light + 8);
  const coreLight = Math.max(16, light - 9);
  const edgeLight = Math.min(70, light + 11);
  const sheenLight = Math.min(78, light + 18);

  return {
    "--bubble-h": String(palette.hue),
    "--bubble-s": cssPercent(saturation),
    "--bubble-l": cssPercent(light),
    "--bubble-top-l": cssPercent(topLight),
    "--bubble-core-l": cssPercent(coreLight),
    "--bubble-edge-l": cssPercent(edgeLight),
    "--bubble-sheen-l": cssPercent(sheenLight),
    "--bubble-alpha": traitBubbleVisuals.alpha.toFixed(3),
    "--bubble-bg-alpha": traitBubbleVisuals.bgAlpha.toFixed(3),
    "--bubble-core-alpha": traitBubbleVisuals.coreAlpha.toFixed(3),
    "--bubble-border-alpha": traitBubbleVisuals.borderAlpha.toFixed(3),
    "--bubble-sheen-alpha": traitBubbleVisuals.sheenAlpha.toFixed(3),
    "--bubble-glow-alpha": traitBubbleVisuals.glowAlpha.toFixed(3),
    "--bubble-glow-blur": `${traitBubbleVisuals.glowBlur}px`,
    "--bubble-opacity": (value > 0 ? traitBubbleVisuals.litOpacity : traitBubbleVisuals.idleOpacity).toFixed(3),
  };
}

function applyTraitBubbleVisuals(el, relevance, side) {
  Object.entries(traitBubbleVisualVars(relevance, side)).forEach(([key, value]) => {
    el.style.setProperty(key, value);
  });
}

function renderTraitBubbles(traits, relevanceByTrait) {
  return traits.map((trait, index) => {
    const relevance = relevanceByTrait.get(trait.trait_id) || 0;
    const scale = relevance ? 0.96 + relevance * 0.1 : 0.92;
    const keywords = (trait.keywords || []).join(" + ");
    const weightText = trait.weight ? ` · 基础权重 ${fmt(trait.weight)}` : "";
    const side = String(trait.trait_id || "").startsWith("participant_b") ? "participant_b" : "participant_a";
    const visualVars = Object.entries(traitBubbleVisualVars(relevance, side))
      .map(([key, value]) => `${key}:${value}`)
      .join("; ");

    return `
      <button class="bubble trait-bubble${relevance ? " lit" : ""}"
              data-trait-id="${escapeHtml(trait.trait_id)}"
              style="--relevance:${relevance}; --bubble-scale:${scale}; --float-delay:${(index % 11) * 0.24}s; ${visualVars}"
              title="${escapeHtml(`${trait.label} · 关联打分 ${fmt(relevance * 100)}${weightText}\n特征词: ${keywords}`)}">
        <strong>${escapeHtml(trait.label)}</strong>
      </button>
    `;
  }).join("");
}

function renderTraitProgressBarList(traits, relevanceByTrait, side) {
  return traits.map((trait) => {
    const relevance = relevanceByTrait.get(trait.trait_id) || 0;
    const score = relevance ? relevance * 100 : Number(trait.weight || 0);
    const barWidth = Math.max(4, Math.min(100, score));
    const isLit = relevance > 0;
    const barColorVar = side === "a" ? "var(--neon-blue)" : "var(--neon-red)";
    const barGlowVar = side === "a" ? "var(--neon-blue-glow)" : "var(--neon-red-glow)";

    return `
      <div class="trait-progress-item${isLit ? " lit" : ""}">
        <div class="trait-progress-header">
          <span class="trait-progress-label">${escapeHtml(trait.label)}</span>
          <span class="trait-progress-val">${fmt(score)}</span>
        </div>
        <div class="trait-progress-track">
          <div class="trait-progress-bar" style="width: ${barWidth}%; background-color: ${barColorVar}; box-shadow: 0 0 8px ${barGlowVar}"></div>
        </div>
      </div>
    `;
  }).join("");
}

function renderEventBubble(event, active, index) {
  const baseSeverity = Number(event.severity) || 54;
  const titleLen = (event.title || "").length;

  // Custom size calculation to let it scale with character count while staying compact.
  const sizeWithText = Math.max(44, Math.min(81, 31 + baseSeverity * 0.42 + (titleLen * 2.2)));

  // Determine dynamic font sizes to prevent text overflow truncation
  let bubbleFontSize = "0.66rem";
  if (titleLen > 8) {
    bubbleFontSize = "0.56rem";
  } else if (titleLen > 5) {
    bubbleFontSize = "0.61rem";
  }

  const sessionText = event.start_session_id && event.end_session_id && event.start_session_id !== event.end_session_id
    ? `#${event.start_session_id}-${event.end_session_id}`
    : `#${event.start_session_id || event.session_ids?.[0] || "--"}`;

  return `
    <button class="bubble event-bubble${active ? " active" : ""}"
            data-event-id="${escapeHtml(event.event_id)}"
            style="--bubble-size:${sizeWithText}px; --bubble-font-size:${bubbleFontSize}; --float-delay:${((Number(event.start_session_id) || index || 0) % 7) * 0.32}s">
      <strong>${escapeHtml(event.title || "事件")}</strong>
      <span>${escapeHtml(sessionText)}</span>
    </button>
  `;
}

async function selectEventBubble(eventId) {
  state.selectedEventId = eventId;
  const graph = state.graph || {};
  const event = (graph.events || []).find((item) => item.event_id === eventId);
  if (!event) return;

  // Re-draw the traits graph layout to map the new brightness
  renderTraitEventGraph();

  const sessionId = event.session_ids?.[0] || event.start_session_id;
  els.eventDetailBody.innerHTML = `
    <section class="event-detail-card" style="border-color:var(--neon-yellow);">
      <div class="row-title">
        <span style="color:var(--neon-yellow);font-weight:600;font-size:0.95rem;">${escapeHtml(event.title || "发生分歧")}</span>
        <span class="badge" style="font-size:0.75rem; color:var(--neon-yellow); background:var(--neon-yellow-dim); border:1px solid rgba(250,209,85,0.2); padding:0 6px; border-radius:4px;">强度: ${fmt(event.severity)}</span>
      </div>
      <p class="row-text" style="color:#fff; margin:0.62rem 0; font-size:0.85rem; line-height:1.5;">${escapeHtml(event.summary || "")}</p>
      <div class="chips">
        ${chip(`发生类型: ${event.finding_type || "关系复盘"}`)}
        ${chip(`当前状态: ${event.resolution_state || "挂留"}`)}
        ${chip(`对应 session: ${(event.session_ids || [sessionId] || []).join(",")}`)}
      </div>
    </section>
    <div class="empty">首个关联 session 脱敏证据载入中...</div>
  `;

  if (sessionId) {
    try {
      const payload = await fetchJson(`/api/sessions/${sessionId}`);
      els.eventDetailBody.innerHTML = `
        <section class="event-detail-card" style="border-color:var(--neon-yellow); margin-bottom:1.5rem;">
          <div class="row-title">
            <span style="color:var(--neon-yellow);font-weight:600;font-size:0.95rem;">${escapeHtml(event.title || "发生分歧")}</span>
            <span class="badge" style="font-size:0.75rem; color:var(--neon-yellow); background:var(--neon-yellow-dim); border:1px solid rgba(250,209,85,0.2); padding:0 6px; border-radius:4px;">强度: ${fmt(event.severity)}</span>
          </div>
          <p class="row-text" style="color:#fff; margin:0.62rem 0; font-size:0.85rem; line-height:1.5;">${escapeHtml(event.summary || "")}</p>
          <div class="chips">
            ${chip(`发生类型: ${event.finding_type || "关系复盘"}`)}
            ${chip(`当前状态: ${event.resolution_state || "挂留"}`)}
            ${chip(`对应 session: ${(event.session_ids || [sessionId] || []).join(",")}`)}
          </div>
        </section>
        ${renderEmbeddedSessionDetail(payload)}
      `;
    } catch (e) {
      console.error(e);
      els.eventDetailBody.querySelector(".empty").innerHTML = `<span style="color:var(--neon-red)">未能拉取脱敏证据：${escapeHtml(e.message)}</span>`;
    }
  }
}

function renderEmbeddedSessionDetail(payload) {
  const session = payload.session;
  const messages = payload.messages || [];
  return `
    <div style="background: rgba(14, 32, 49, 0.4); border:1px solid var(--glass-border); border-radius:8px; padding:1rem;">
      <h4 style="font-size:0.8rem; color:#fff; margin-bottom:0.75rem; display:flex; align-items:center; gap:6px;">
        <span style="width:3px;height:10px;background:var(--neon-blue);border-radius:1px;"></span>
        关联会话 #${session.session_id} 定量指标：
      </h4>
      <div class="detail-grid">
        ${detailScore(`${participantALabel()}情绪`, session.user_a_emotion_score)}
        ${detailScore(`${participantBLabel()}情绪`, session.user_b_emotion_score)}
        ${detailScore(closenessLabel(), session.sweetness_score)}
        ${detailScore("关心程度", session.care_score)}
        ${detailScore("冷淡阻碍", session.coldness_score)}
      </div>
      <p class="row-text" style="margin: 0.88rem 0; color:#fff; font-size:0.82rem;">${escapeHtml(session.vibe || "")}</p>
      <h4 style="font-size:0.8rem; color:#fff; margin: 1rem 0 0.5rem 0;" class="detail-heading">脱敏证据片段：</h4>
      ${renderMessageList(messages)}
    </div>
  `;
}

// 15. Immerisve Ocean Canvas Background particle simulation
function startOceanBackdropEngine() {
  const canvas = els.oceanCanvas;
  if (!canvas) return;
  const ctx = canvas.getContext("2d");

  let width, height;
  let particles = [];
  let creatures = [];
  let mouse = { x: null, y: null, targetX: null, targetY: null, active: false };

  function resize() {
    width = canvas.width = window.innerWidth;
    height = canvas.height = window.innerHeight;
  }

  window.addEventListener("resize", resize);
  resize();

  // Create deep ocean marine gentle bubbles (increased density)
  const particleCount = Math.min(120, Math.floor(width / 12));
  for (let i = 0; i < particleCount; i++) {
    particles.push({
      x: Math.random() * width,
      y: Math.random() * height,
      size: Math.random() * 4.5 + 0.8,
      speedY: Math.random() * -0.38 - 0.1, // Rise upwards slowly
      speedX: Math.random() * 0.22 - 0.11, // Drift sideways
      alpha: Math.random() * 0.38 + 0.04,
      offset: Math.random() * 100 // Wave sine offset
    });
  }

  // Create stylized swimming bioluminescent creatures
  const creatureCount = 12;
  for (let i = 0; i < creatureCount; i++) {
    creatures.push({
      x: Math.random() * width,
      y: 100 + Math.random() * (height - 200),
      size: Math.random() * 10 + 8, // size/length
      speedX: Math.random() * 0.35 + 0.15, // swim speed
      type: i % 2 === 0 ? "fish" : "jellyfish",
      phase: Math.random() * Math.PI * 2,
      wagSpeed: Math.random() * 0.04 + 0.015,
      opacity: Math.random() * 0.08 + 0.06
    });
  }

  // Monitor mouse momentum ripples
  window.addEventListener("mousemove", (e) => {
    mouse.targetX = e.clientX;
    mouse.targetY = e.clientY;
    mouse.active = true;
  });

  window.addEventListener("mouseleave", () => {
    mouse.active = false;
  });

  // Flow animation loop
  function animate(t) {
    ctx.clearRect(0, 0, width, height);

    // 1. Draw seawater gradient caustics rays
    const causticOffset = Math.sin(t * 0.0004) * 44;
    const gradient = ctx.createRadialGradient(
      width / 2 + causticOffset, -50, 20,
      width / 2, height / 2, Math.max(width, height)
    );
    gradient.addColorStop(0, "rgba(12, 74, 110, 0.35)");
    gradient.addColorStop(0.4, "rgba(2, 12, 27, 0.12)");
    gradient.addColorStop(1, "rgba(2, 12, 27, 0.0)");

    ctx.fillStyle = gradient;
    ctx.fillRect(0, 0, width, height);

    // Lerp mouse coordinates
    if (mouse.x === null) {
      mouse.x = mouse.targetX;
      mouse.y = mouse.targetY;
    } else if (mouse.active) {
      mouse.x += (mouse.targetX - mouse.x) * 0.08;
      mouse.y += (mouse.targetY - mouse.y) * 0.08;
    }

    // 2. Drive and render sea creatures BEFORE bubbles so bubbles float on top
    creatures.forEach((c) => {
      if (c.type === "fish") {
        c.x += c.speedX;
        c.y += Math.sin(t * 0.001 + c.phase) * 0.12;
        if (c.x > width + c.size * 2) {
          c.x = -c.size * 2;
          c.y = 100 + Math.random() * (height - 200);
        }

        ctx.save();
        ctx.translate(c.x, c.y);
        ctx.fillStyle = `rgba(56, 189, 248, ${c.opacity})`;
        ctx.strokeStyle = `rgba(255, 255, 255, ${c.opacity * 1.5})`;
        ctx.lineWidth = 1;

        // Body shape ellipse
        ctx.beginPath();
        ctx.moveTo(-c.size, 0); // nose
        ctx.quadraticCurveTo(0, -c.size / 3.2, c.size * 0.6, 0); // back
        ctx.quadraticCurveTo(0, c.size / 3.2, -c.size, 0); // bottom
        ctx.fill();
        ctx.stroke();

        // Wagging tail fin
        ctx.save();
        ctx.translate(-c.size, 0);
        const tailWag = Math.sin(t * c.wagSpeed + c.phase) * 0.35;
        ctx.rotate(tailWag);
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.lineTo(-c.size * 0.45, -c.size * 0.28);
        ctx.lineTo(-c.size * 0.32, 0);
        ctx.lineTo(-c.size * 0.45, c.size * 0.28);
        ctx.closePath();
        ctx.fillStyle = `rgba(56, 189, 248, ${c.opacity * 1.3})`;
        ctx.fill();
        ctx.restore();

        ctx.restore();
      } else {
        // Jellyfish pulses upwards and sideways drift
        c.y -= 0.16;
        c.x += Math.sin(t * 0.0008 + c.phase) * 0.12;
        if (c.y < -c.size * 2) {
          c.y = height + c.size * 2;
          c.x = Math.random() * width;
        }

        ctx.save();
        ctx.translate(c.x, c.y);
        const pulse = Math.sin(t * 0.0014 + c.phase) * 0.12 + 1.0;
        ctx.scale(pulse, pulse);
        ctx.fillStyle = `rgba(244, 63, 94, ${c.opacity})`;
        ctx.strokeStyle = `rgba(255, 255, 255, ${c.opacity * 1.6})`;
        ctx.lineWidth = 1;

        // Dome umbrella head
        ctx.beginPath();
        ctx.arc(0, 0, c.size * 0.5, Math.PI, 0, false);
        ctx.quadraticCurveTo(c.size * 0.2, c.size * 0.1, 0, 0);
        ctx.quadraticCurveTo(-c.size * 0.2, c.size * 0.1, -c.size * 0.5, 0);
        ctx.fill();
        ctx.stroke();

        // Wavy tentacles
        const wave = Math.sin(t * 0.0025 + c.phase);
        ctx.strokeStyle = `rgba(244, 63, 94, ${c.opacity * 0.85})`;
        ctx.beginPath();
        for (let j = -2; j <= 2; j++) {
          const tx = j * (c.size * 0.12);
          ctx.moveTo(tx, 0);
          ctx.bezierCurveTo(
            tx + wave * 3.5, c.size * 0.4,
            tx - wave * 3.5, c.size * 0.8,
            tx + wave * 2, c.size * 1.2
          );
        }
        ctx.stroke();

        ctx.restore();
      }
    });

    // 3. Drive aquatic floating bubbles
    particles.forEach((p) => {
      p.y += p.speedY;
      p.x += p.speedX + Math.sin((p.y + p.offset) * 0.015) * 0.15; // horizontal oscillation

      // Wrap boundaries smoothly
      if (p.y < -15) {
        p.y = height + 15;
        p.x = Math.random() * width;
      }
      p.x = (p.x + width) % width;

      // Mouse interactive repelling repulsion force
      if (mouse.active && mouse.x !== null) {
        const dx = p.x - mouse.x;
        const dy = p.y - mouse.y;
        const dist = Math.sqrt(dx * dx + dy * dy);
        if (dist < 150) {
          const force = (150 - dist) / 150;
          // Gentle drift away
          p.x += (dx / dist) * force * 1.5;
          p.y += (dy / dist) * force * 1.5;
        }
      }

      // Render floating glassmorphic bubble circles
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);

      // Bubble ring glow
      ctx.strokeStyle = `rgba(56, 189, 248, ${p.alpha * 0.5})`;
      ctx.lineWidth = 0.8;
      ctx.stroke();

      // Transparent refractive highlighting center
      ctx.fillStyle = `rgba(255, 255, 255, ${p.alpha * 0.12})`;
      ctx.fill();
    });

    requestAnimationFrame(animate);
  }

  requestAnimationFrame(animate);
}

// 15b. Localized "living sea" canvas behind the trait/event bubble board.
// Draws layered wave bands, drifting light caustics and rising micro-bubbles.
// Renders only while the map page is visible to stay cheap.
function startMapOceanEngine() {
  const canvas = els.mapOceanCanvas;
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const host = canvas.parentElement; // .bubble-space-container
  let width = 0;
  let height = 0;
  let ratio = window.devicePixelRatio || 1;
  let drops = [];
  let lastDrawTime = 0;
  const frameIntervalMs = 1000 / 30;

  function resize() {
    if (!host) return false;
    const rect = host.getBoundingClientRect();
    if (rect.width < 40 || rect.height < 40) {
      width = 0;
      height = 0;
      return false;
    }

    const nextRatio = window.devicePixelRatio || 1;
    const nextWidth = rect.width;
    const nextHeight = rect.height;
    if (
      drops.length &&
      Math.abs(nextWidth - width) < 1 &&
      Math.abs(nextHeight - height) < 1 &&
      nextRatio === ratio
    ) {
      return true;
    }

    width = nextWidth;
    height = nextHeight;
    ratio = nextRatio;
    canvas.width = Math.floor(width * ratio);
    canvas.height = Math.floor(height * ratio);
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);

    // Seed rising bubbles proportional to area
    const count = Math.min(46, Math.floor(width / 26));
    drops = Array.from({ length: count }, () => ({
      x: Math.random() * width,
      y: Math.random() * height,
      r: Math.random() * 3.4 + 0.7,
      speed: Math.random() * 0.35 + 0.12,
      drift: Math.random() * 0.5 + 0.2,
      phase: Math.random() * Math.PI * 2,
      alpha: Math.random() * 0.32 + 0.05,
    }));
    return true;
  }

  const ownerPage = canvas.closest(".page");
  function isVisible() {
    // Only render while the trait/event page is the active tab.
    return !ownerPage || ownerPage.classList.contains("active");
  }

  function ensureReadyToDraw() {
    if (!isVisible()) return false;
    const rect = host?.getBoundingClientRect();
    if (!rect || rect.width < 40 || rect.height < 40) return false;
    if (Math.abs(rect.width - width) > 1 || Math.abs(rect.height - height) > 1 || !drops.length) {
      return resize();
    }
    return width > 0 && height > 0;
  }

  function requestResize() {
    requestAnimationFrame(() => {
      resize();
      requestAnimationFrame(resize);
    });
  }

  function wave(t, yBase, amp, wl, speed, color) {
    ctx.beginPath();
    ctx.moveTo(0, height);
    for (let x = 0; x <= width; x += 8) {
      const y = yBase + Math.sin(x / wl + t * speed) * amp + Math.sin(x / (wl * 0.5) + t * speed * 1.6) * (amp * 0.4);
      ctx.lineTo(x, y);
    }
    ctx.lineTo(width, height);
    ctx.closePath();
    ctx.fillStyle = color;
    ctx.fill();
  }

  function animate(time) {
    if (!ensureReadyToDraw()) {
      requestAnimationFrame(animate);
      return;
    }
    if (lastDrawTime && time - lastDrawTime < frameIntervalMs) {
      requestAnimationFrame(animate);
      return;
    }
    lastDrawTime = time;

    const t = time * 0.001;
    ctx.clearRect(0, 0, width, height);

    // 1. Sweeping light caustic from above
    const sweep = (Math.sin(t * 0.18) * 0.5 + 0.5) * width;
    const glow = ctx.createRadialGradient(sweep, -60, 30, sweep, height * 0.5, Math.max(width, height));
    glow.addColorStop(0, "rgba(76, 196, 245, 0.10)");
    glow.addColorStop(0.4, "rgba(76, 196, 245, 0.03)");
    glow.addColorStop(1, "rgba(2, 12, 27, 0)");
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, width, height);

    // 2. Layered translucent wave bands near the floor
    wave(t, height * 0.82, 14, 150, 0.6, "rgba(20, 70, 110, 0.18)");
    wave(t, height * 0.9, 11, 110, -0.9, "rgba(12, 50, 80, 0.22)");
    wave(t, height * 0.97, 9, 90, 1.25, "rgba(8, 36, 60, 0.3)");

    // 3. Rising refractive micro-bubbles
    drops.forEach((d) => {
      d.y -= d.speed;
      d.x += Math.sin(t + d.phase) * d.drift * 0.3;
      if (d.y < -10) {
        d.y = height + 10;
        d.x = Math.random() * width;
      }
      ctx.beginPath();
      ctx.arc(d.x, d.y, d.r, 0, Math.PI * 2);
      ctx.strokeStyle = `rgba(120, 215, 255, ${d.alpha * 0.7})`;
      ctx.lineWidth = 0.7;
      ctx.stroke();
      ctx.fillStyle = `rgba(255, 255, 255, ${d.alpha * 0.14})`;
      ctx.fill();
    });

    requestAnimationFrame(animate);
  }

  window.addEventListener("resize", requestResize);
  window.addEventListener("map-ocean:resize", requestResize);
  if (window.ResizeObserver && host) {
    const observer = new ResizeObserver(requestResize);
    observer.observe(host);
  }
  // Re-measure after first paint and again after graph content settles.
  requestResize();
  setTimeout(requestResize, 400);
  requestAnimationFrame(animate);
}

async function reloadAll() {
  try {
    setStatus("加载数据中...");
    await loadSummary();
    const loadSteps = [
      ["会话", () => loadSessions()],
      ["事件", () => loadFindings()],
      ["趋势", () => loadTrend()],
      ["配置", () => loadAgentConfig()],
      ["对象", () => loadObjectWorkspace()],
      ["特质图", () => loadTraitEventGraph()],
    ];
    const failures = [];
    for (const [label, task] of loadSteps) {
      try {
        await task();
      } catch (error) {
        failures.push(`${label}:${error.message}`);
      }
    }
    renderAgentMessages();
    setStatus(failures.length ? `已连接（部分加载异常：${failures.join("；")}）` : "已连接", failures.length > 0);
  } catch (error) {
    setStatus(`已连接（加载异常：${error.message}）`, true);
  }
}

// 16. Map Event Listeners
els.metricSelect.addEventListener("change", loadTrend);

els.trendCanvas.addEventListener("mousemove", (event) => {
  const rect = els.trendCanvas.getBoundingClientRect();
  state.trendHover = {
    x: event.clientX - rect.left,
    y: event.clientY - rect.top,
  };
  drawTrend();
});

els.trendCanvas.addEventListener("mouseleave", () => {
  state.trendHover = null;
  els.trendTooltip.classList.add("hidden");
  drawTrend();
});

els.navTabs.forEach((tab) => {
  tab.addEventListener("click", () => showPage(tab.dataset.pageTarget));
});

els.homeButton?.addEventListener("click", () => {
  showPage("agent");
  newAgentChat();
});

els.sidebarToggle?.addEventListener("click", () => {
  setSidebarCollapsed(!document.body.classList.contains("sidebar-collapsed"));
});

els.systemStatusButton.addEventListener("click", () => openSystemStatus().catch((error) => {
  els.systemStatusBody.innerHTML = `<div class="empty text-neon-red">获取系统指标失败：${escapeHtml(error.message)}</div>`;
}));

els.systemStatusClose.addEventListener("click", () => els.systemStatusDialog.close());

els.searchButton.addEventListener("click", () => runSearch().catch((error) => setStatus(`检索中断：${error.message}`, true)));

els.pkStartButton.addEventListener("click", () => enterPkWorkspace({ revealResult: false }));

els.pkRoundButton.addEventListener("click", () => continuePk().catch((error) => {
  enterPkWorkspace({ revealResult: true, focus: false });
  els.pkResult.innerHTML = `<div class="empty text-neon-red">评估连带故障：${escapeHtml(error.message)}</div>`;
}));

els.pkLoadButton.addEventListener("click", () => loadSelectedPkSession().catch((error) => {
  enterPkWorkspace({ revealResult: true, focus: false });
  els.pkResult.innerHTML = `<div class="empty text-neon-red">加载 PK 记录失败：${escapeHtml(error.message)}</div>`;
}));

els.pkHistoryToggle.addEventListener("click", (event) => {
  event.stopPropagation();
  toggleHistoryMenu(els.pkHistoryMenu, els.pkHistoryToggle);
});

els.pkPerspectiveButtons.forEach((button) => {
  button.addEventListener("click", () => setDotGroup(els.pkPerspectiveButtons, "pkPerspective", button.dataset.pkPerspective));
});

els.pkRoundInput.addEventListener("keydown", (event) => {
  if ((event.metaKey || event.ctrlKey) && event.key === "Enter" && !isComposingInput(event)) {
    continuePk().catch((error) => {
      enterPkWorkspace({ revealResult: true, focus: false });
      els.pkResult.innerHTML = `<div class="empty text-neon-red">提交连带中断：${escapeHtml(error.message)}</div>`;
    });
  }
});

els.pkImageInput?.addEventListener("change", () => {
  state.pkAttachments = attachmentSummaries(els.pkImageInput.files);
  updateAttachmentLabel(els.pkAttachmentLabel, state.pkAttachments);
});

els.agentConfigReloadButton.addEventListener("click", () => loadAgentConfig().catch((error) => setConfigStatus(`配置载入失败：${error.message}`, true)));

els.agentConfigSaveButton.addEventListener("click", () => saveAgentConfig().catch((error) => setConfigStatus(`配置保存失败：${error.message}`, true)));

els.objectCreateButton?.addEventListener("click", openObjectCreateDialog);
els.objectCreateClose?.addEventListener("click", () => els.objectCreateDialog?.close());
els.objectSwitchSelect?.addEventListener("change", (event) => {
  const selected = event.target.value;
  activateObject(selected).catch((error) => {
    renderObjectSwitch(state.activeObject?.object_id || "");
    setConfigStatus(`对象切换失败：${error.message}`, true);
  });
});
els.objectAddRedactionRow?.addEventListener("click", addRedactionRow);
els.objectRedactionRows?.addEventListener("click", (event) => {
  const button = event.target.closest("[data-redaction-remove]");
  if (!button) return;
  const row = button.closest("[data-redaction-row]");
  row?.remove();
  if (!els.objectRedactionRows.querySelector("[data-redaction-row]")) addRedactionRow();
});
els.objectCreateForm?.addEventListener("submit", (event) => {
  event.preventDefault();
  if (els.objectCreateSubmit) els.objectCreateSubmit.disabled = true;
  setObjectStatus("创建中...");
  createObjectFromDialog()
    .catch((error) => setObjectStatus(`创建失败：${error.message}`, true))
    .finally(() => {
      if (els.objectCreateSubmit) els.objectCreateSubmit.disabled = false;
    });
});
els.objectPipelinePanel?.addEventListener("click", (event) => {
  const stepButton = event.target.closest("[data-object-step]");
  if (stepButton) {
    stepButton.disabled = true;
    runObjectPipelineStep(stepButton.dataset.objectStep).catch((error) => renderObjectPipelineError(error.message));
    return;
  }
  const runAll = event.target.closest("[data-object-run-all]");
  if (runAll) {
    runAll.disabled = true;
    runObjectPipelineAll().catch((error) => renderObjectPipelineError(error.message));
  }
});

els.configTextProvider?.addEventListener("change", refreshProviderFieldViews);
els.configImageProvider?.addEventListener("change", refreshProviderFieldViews);
els.configTextProviderFields?.addEventListener("input", (event) => {
  const target = event.target;
  if (target instanceof HTMLInputElement && target.dataset.providerField === "model" && els.configTextModel) {
    els.configTextModel.value = target.value;
  }
});
els.configImageProviderFields?.addEventListener("input", (event) => {
  const target = event.target;
  if (target instanceof HTMLInputElement && target.dataset.providerField === "image_model" && els.configImageModel) {
    els.configImageModel.value = target.value;
  }
});

els.agentSoulTemplateSelect.addEventListener("change", () => applySoulTemplate(els.agentSoulTemplateSelect.value));

els.agentSoulConfigInput.addEventListener("input", () => {
  if (els.agentSoulTemplateSelect) {
    els.agentSoulTemplateSelect.value = "custom";
  }
});

els.agentButton.addEventListener("click", () => {
  if (state.agentRunning) {
    stopAgentRun();
    return;
  }
  runAgent().catch((error) => {
    if (isAbortError(error)) return;
    renderAgentPendingWorkspace(`<div class="empty text-neon-red">Agent 处理异常：${escapeHtml(error.message)}</div>`, "Agent 处理异常");
    setAgentRunning(false);
  });
});

els.agentImageInput?.addEventListener("change", () => {
  addAgentImageAttachments(els.agentImageInput.files).catch((error) => {
    renderAgentPendingWorkspace(`<div class="empty text-neon-red">图片读取失败：${escapeHtml(error.message)}</div>`, "图片读取失败");
  });
});

els.agentInput.addEventListener("paste", (event) => {
  const files = imageFilesFromClipboard(event);
  if (!files.length) return;
  event.preventDefault();
  addAgentImageAttachments(files, { generatedName: true }).catch((error) => {
    renderAgentPendingWorkspace(`<div class="empty text-neon-red">图片读取失败：${escapeHtml(error.message)}</div>`, "图片读取失败");
  });
});

els.agentAttachmentPreview?.addEventListener("click", (event) => {
  const button = event.target.closest("[data-remove-attachment]");
  if (button) {
    event.stopPropagation();
    removeAgentAttachment(button.dataset.removeAttachment || "");
    return;
  }
  const card = event.target.closest("[data-preview-attachment]");
  if (!card) return;
  openImagePreview(card.dataset.previewAttachment || "");
});

els.agentResult?.addEventListener("click", handleAgentComicClick);
els.agentResult?.addEventListener("click", handleAgentSlideClick);
els.agentResult?.addEventListener("click", handleAgentDetailsSummaryClick);
els.agentResult?.addEventListener("toggle", (event) => {
  const details = event.target.closest?.("[data-agent-context-key]");
  if (!details || !els.agentResult?.contains(details)) return;
  setAgentDetailsOpenState(details.dataset.agentContextKey || "", details.open);
}, true);

function handleAgentDetailsSummaryClick(event) {
  const summary = event.target.closest?.("summary");
  if (!summary || !els.agentResult?.contains(summary)) return;
  const details = summary.parentElement;
  if (!details || details.tagName !== "DETAILS") return;
  setAgentDetailsOpenState(details.dataset.agentContextKey || "", !details.open);
}

els.imagePreviewClose?.addEventListener("click", closeImagePreview);
els.imagePreviewDialog?.addEventListener("click", (event) => {
  if (event.target === els.imagePreviewDialog) {
    closeImagePreview();
  }
});
els.imagePreviewDialog?.addEventListener("close", () => {
  if (els.imagePreviewImage) {
    els.imagePreviewImage.removeAttribute("src");
  }
});

els.agentInput.addEventListener("keydown", (event) => {
  if ((event.metaKey || event.ctrlKey) && event.key === "Enter" && !isComposingInput(event)) {
    event.preventDefault();
    if (state.agentRunning) {
      stopAgentRun();
      return;
    }
    runAgent().catch((error) => {
      if (isAbortError(error)) return;
      renderAgentPendingWorkspace(`<div class="empty text-neon-red">Agent 处理失败：${escapeHtml(error.message)}</div>`, "Agent 处理失败");
      setAgentRunning(false);
    });
  }
});

els.agentLoadButton.addEventListener("click", () => loadSelectedAgentRun().catch((error) => {
  renderAgentWorkspace(`<div class="empty text-neon-red">历史记录加载失败：${escapeHtml(error.message)}</div>`);
}));

els.agentHistoryToggle.addEventListener("click", (event) => {
  event.stopPropagation();
  toggleHistoryMenu(els.agentHistoryMenu, els.agentHistoryToggle);
});

els.agentNewButton?.addEventListener("click", newAgentChat);

document.addEventListener("click", (event) => {
  const voiceToggle = event.target.closest("[data-voice-toggle]");
  if (voiceToggle) {
    event.preventDefault();
    toggleVoicePlayer(voiceToggle);
    return;
  }
  const voiceSeek = event.target.closest("[data-voice-seek]");
  if (voiceSeek) {
    event.preventDefault();
    seekVoicePlayer(voiceSeek, event);
    return;
  }
  const voiceTranscriptToggle = event.target.closest("[data-voice-transcript-toggle]");
  if (voiceTranscriptToggle) {
    event.preventDefault();
    toggleVoiceTranscript(voiceTranscriptToggle);
    return;
  }
  if (!event.target.closest(".history-picker")) {
    closeHistoryMenus();
  }
});

document.addEventListener("play", (event) => {
  if (!event.target.classList?.contains("voice-audio")) return;
  pauseOtherVoicePlayers(event.target);
  syncVoicePlayer(event.target.closest("[data-voice-player]"));
}, true);

document.addEventListener("pause", (event) => {
  if (!event.target.classList?.contains("voice-audio")) return;
  syncVoicePlayer(event.target.closest("[data-voice-player]"));
}, true);

document.addEventListener("ended", (event) => {
  if (!event.target.classList?.contains("voice-audio")) return;
  syncVoicePlayer(event.target.closest("[data-voice-player]"));
}, true);

document.addEventListener("timeupdate", (event) => {
  if (!event.target.classList?.contains("voice-audio")) return;
  syncVoicePlayer(event.target.closest("[data-voice-player]"));
}, true);

document.addEventListener("loadedmetadata", (event) => {
  if (!event.target.classList?.contains("voice-audio")) return;
  syncVoicePlayer(event.target.closest("[data-voice-player]"));
}, true);

els.agentInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !isComposingInput(event)) {
    event.preventDefault();
    if (state.agentRunning) {
      stopAgentRun();
      return;
    }
    runAgent().catch((error) => {
      if (isAbortError(error)) return;
      renderAgentPendingWorkspace(`<div class="empty text-neon-red">Agent 处理失败：${escapeHtml(error.message)}</div>`, "Agent 处理失败");
      setAgentRunning(false);
    });
  }
});

els.searchInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !isComposingInput(event)) {
    event.preventDefault();
    runSearch().catch((error) => setStatus(`检索中断：${error.message}`, true));
  }
});

els.searchType.addEventListener("change", () => {
  if (els.searchInput.value.trim()) {
    runSearch().catch((error) => setStatus(`检索中断：${error.message}`, true));
  }
});

els.flagFilter.addEventListener("change", loadSessions);
els.sessionOrder.addEventListener("change", loadSessions);
els.findingFilter.addEventListener("change", loadFindings);
els.severityFilter.addEventListener("change", loadFindings);
function refreshTraitEventGraph() {
  state.graph = null;
  state.selectedEventId = null;
  loadTraitEventGraph().catch((error) => setStatus(`性格特质载入失败：${error.message}`, true));
}
els.graphSeverityFilter?.addEventListener("input", refreshTraitEventGraph);
els.graphSeverityFilter?.addEventListener("change", refreshTraitEventGraph);

window.addEventListener("resize", () => {
  loadTrend().catch(() => {});
});

// Drive everything
restoreSidebarState();
startOceanBackdropEngine();
startMapOceanEngine();
reloadAll();
