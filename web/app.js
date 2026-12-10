const elements = {
  company: document.querySelector("#company"),
  position: document.querySelector("#position"),
  type: document.querySelector("#type"),
  search: document.querySelector("#search"),
  difficulty: document.querySelector("#difficulty"),
  period: document.querySelector("#period"),
  companyOptions: document.querySelector("#company-options"),
  questionList: document.querySelector("#question-list"),
  resultsTitle: document.querySelector("#results-title"),
  totalCount: document.querySelector("#total-count"),
  leetcodeCount: document.querySelector("#leetcode-count"),
  designCount: document.querySelector("#design-count"),
  behavioralCount: document.querySelector("#behavioral-count"),
  positionNotice: document.querySelector("#position-notice"),
  errorMessage: document.querySelector("#error-message"),
  resultsSection: document.querySelector(".results-section"),
  loadMoreButton: document.querySelector("#load-more-button"),
  refreshButton: document.querySelector("#refresh-button"),
  syncIndicator: document.querySelector("#sync-indicator"),
  syncLabel: document.querySelector("#sync-label"),
};

let companiesLoaded = false;
let searchTimer;
let currentRequest = 0;
let loadedCount = 0;
let totalResults = 0;
const pageSize = 50;

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
}

function setSyncStatus(state, message) {
  elements.syncIndicator.className = `status-dot ${state}`;
  elements.syncLabel.textContent = message;
}

function formatTimestamp(value) {
  if (!value) return "Not refreshed yet";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Refresh status unavailable";
  return `Checked ${date.toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}`;
}

function updateCompanyOptions(companies) {
  if (companiesLoaded) return;
  const fragment = document.createDocumentFragment();
  for (const company of companies) {
    const option = document.createElement("option");
    option.value = company;
    fragment.append(option);
  }
  elements.companyOptions.replaceChildren(fragment);
  companiesLoaded = true;
}

function renderCard(question) {
  const typeLabel = {
    leetcode: "LeetCode",
    "system-design": "System design",
    behavioral: "Behavioral",
  }[question.type] || "Question";
  const difficulty = question.difficulty
    ? `<span class="difficulty ${escapeHtml(question.difficulty.toLowerCase())}">${escapeHtml(question.difficulty)}</span>`
    : "";
  const topics = (question.topics || []).slice(0, 5)
    .map((topic) => `<span class="tag">${escapeHtml(topic)}</span>`)
    .join("");
  const windows = (question.time_windows || [])
    .map((window) => `<span class="window-tag">${escapeHtml(window)}</span>`)
    .join("");
  const trending = question.trending ? `<span class="trend-pill">Trending · last 30 days</span>` : "";
  const company = question.company
    ? `<span>${escapeHtml(question.company)} · position not specified</span>`
    : `<span>General practice · not company-specific</span>`;
  const problemLink = question.link
    ? `<a href="${escapeHtml(question.link)}" target="_blank" rel="noreferrer">Open problem ↗</a>`
    : "";
  const sourceLink = question.source_url
    ? `<a href="${escapeHtml(question.source_url)}" target="_blank" rel="noreferrer">Source ↗</a>`
    : "";
  const rate = Number.parseFloat(question.acceptance_rate);
  const frequency = Number.parseFloat(question.frequency);
  const popularity = question.company_count > 1
    ? `Asked by ${question.company_count} companies${question.asked_by?.length ? ` (${question.asked_by.slice(0, 3).join(", ")}…)` : ""}`
    : "";
  const metrics = [
    Number.isFinite(frequency) ? `All-time frequency ${frequency.toFixed(1)}` : "",
    popularity,
    Number.isFinite(rate) ? `Acceptance ${(rate * 100).toFixed(1)}%` : "",
  ].filter(Boolean).join(" · ");

  return `
    <article class="question-card">
      <div class="card-topline">
        <span class="type-pill ${escapeHtml(question.type)}">${typeLabel}</span>
        ${difficulty}
        ${trending}
      </div>
      <h3>${escapeHtml(question.title)}</h3>
      ${topics ? `<div class="tag-row">${topics}</div>` : ""}
      ${windows ? `<div class="tag-row">${windows}</div>` : ""}
      <div class="card-footer">
        <span>${company}${metrics ? ` · ${escapeHtml(metrics)}` : ""}</span>
        <span>${problemLink}${problemLink && sourceLink ? " · " : ""}${sourceLink}</span>
      </div>
    </article>`;
}

function renderQuestions(data, append) {
  updateCompanyOptions(data.companies || []);
  elements.resultsSection.setAttribute("aria-busy", "false");
  elements.resultsTitle.textContent = data.selected_company
    ? `${data.selected_company} interview questions`
    : "Interview question collection";
  elements.totalCount.textContent = data.total;
  totalResults = data.total;
  elements.leetcodeCount.textContent = data.counts.leetcode;
  elements.designCount.textContent = data.counts["system-design"];
  elements.behavioralCount.textContent = data.counts.behavioral;
  elements.positionNotice.textContent = data.selected_position
    ? `Position “${data.selected_position}”: ${data.position_notice}`
    : data.position_notice;
  elements.errorMessage.hidden = true;
  if (append) {
    elements.questionList.insertAdjacentHTML("beforeend", data.results.map(renderCard).join(""));
  } else {
    loadedCount = 0;
    elements.questionList.innerHTML = data.results.length
      ? data.results.map(renderCard).join("")
      : `<div class="empty-state">
        <strong>No questions match these filters.</strong>
        Try another company, time period, or search term, or clear a filter.
      </div>`;
  }
  loadedCount += data.results.length;
  elements.loadMoreButton.hidden = !data.has_more;
  elements.loadMoreButton.textContent = `Load more questions (${Math.max(0, totalResults - loadedCount)} remaining)`;
  setSyncStatus("ready", formatTimestamp(data.refreshed_at));
}

function showError(message) {
  elements.resultsSection.setAttribute("aria-busy", "false");
  elements.errorMessage.textContent = message;
  elements.errorMessage.hidden = false;
  setSyncStatus("error", "Could not load the latest questions");
}

async function loadQuestions(offset = 0, append = false) {
  const requestId = ++currentRequest;
  const params = new URLSearchParams();
  for (const [key, element] of Object.entries({
    company: elements.company,
    position: elements.position,
    type: elements.type,
    search: elements.search,
    difficulty: elements.difficulty,
    period: elements.period,
  })) {
    if (element.value.trim()) params.set(key, element.value.trim());
  }
  params.set("offset", String(offset));
  params.set("limit", String(pageSize));

  elements.resultsSection.setAttribute("aria-busy", "true");
  try {
    const response = await fetch(`/api/questions?${params.toString()}`);
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not load questions.");
    if (requestId === currentRequest) renderQuestions(data, append);
  } catch (error) {
    if (requestId === currentRequest) showError(error.message);
  }
}

function loadMoreQuestions() {
  if (loadedCount < totalResults) loadQuestions(loadedCount, true);
}

function scheduleSearch() {
  window.clearTimeout(searchTimer);
  searchTimer = window.setTimeout(reloadActive, 180);
}

async function refreshSources() {
  elements.refreshButton.disabled = true;
  elements.refreshButton.textContent = "Refreshing…";
  setSyncStatus("busy", "Checking for source updates…");
  try {
    const response = await fetch("/api/refresh", { method: "POST" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not refresh sources.");
    await loadQuestions();
  } catch (error) {
    showError(error.message);
  } finally {
    elements.refreshButton.disabled = false;
    elements.refreshButton.textContent = "Refresh sources";
  }
}

for (const element of [
  elements.company,
  elements.position,
  elements.search,
]) {
  element.addEventListener("input", scheduleSearch);
}
for (const element of [
  elements.type,
  elements.difficulty,
  elements.period,
]) {
  element.addEventListener("change", () => loadQuestions());
}
elements.refreshButton.addEventListener("click", refreshSources);
elements.loadMoreButton.addEventListener("click", loadMoreQuestions);

// ---- Tabs: questions and prep path ----

const tabs = document.querySelectorAll(".tab");
const panels = { path: "#panel-path" };
let activeTab = "questions";

function safeUrl(value) {
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : "";
  } catch {
    return "";
  }
}

function showTab(name) {
  activeTab = name;
  for (const tab of tabs) {
    const selected = tab.dataset.tab === name;
    tab.classList.toggle("active", selected);
    tab.setAttribute("aria-selected", String(selected));
  }
  elements.resultsSection.hidden = name !== "questions";
  for (const [key, selector] of Object.entries(panels)) {
    document.querySelector(selector).hidden = key !== name;
  }
  for (const field of document.querySelectorAll(".questions-only")) field.hidden = name !== "questions";
  reloadActive();
}

function reloadActive() {
  if (activeTab === "questions") loadQuestions();
  else if (activeTab === "path") loadPath();
}

async function getJson(path, params) {
  const response = await fetch(`${path}?${new URLSearchParams(params)}`);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Request failed.");
  return data;
}

const companyParam = () => ({ company: elements.company.value.trim() });

// Topic multi-select: nothing ticked means all topics
const topicMenu = document.querySelector("#topics");
const allTopics = document.querySelector("#topics-all");
const topicBoxes = [...topicMenu.querySelectorAll("input[value]")];
const selectedTopics = () => topicBoxes.filter((box) => box.checked);

topicMenu.addEventListener("change", (event) => {
  if (event.target === allTopics) for (const box of topicBoxes) box.checked = false;
  const selected = selectedTopics();
  allTopics.checked = !selected.length;
  document.querySelector("#topics-summary").textContent = !selected.length
    ? "All topics"
    : selected.length === 1 ? selected[0].parentElement.textContent.trim() : `${selected.length} topics`;
});
document.addEventListener("click", (event) => {
  if (!topicMenu.contains(event.target)) topicMenu.open = false;
});
topicMenu.addEventListener("keydown", (event) => {
  if (event.key !== "Escape") return;
  topicMenu.open = false;
  topicMenu.querySelector("summary").focus();
});

// Prep path, with checkbox progress kept in this browser only
function readProgress() {
  try { return new Set(JSON.parse(localStorage.getItem("prep-progress") || "[]")); } catch { return new Set(); }
}
function saveProgress(done) {
  try { localStorage.setItem("prep-progress", JSON.stringify([...done])); } catch { /* storage unavailable */ }
}

async function loadPath() {
  const error = document.querySelector("#path-error");
  const output = document.querySelector("#path-output");
  error.hidden = true;
  try {
    const params = {
      ...companyParam(),
      role: elements.position.value.trim(),
      level: document.querySelector("#level").value,
      weeks: document.querySelector("#weeks").value,
      hours: document.querySelector("#hours").value,
      topics: selectedTopics().map((box) => box.value).join(","),
    };
    renderPath(await getJson("/api/path", params), output);
  } catch (failure) {
    output.innerHTML = "";
    error.textContent = failure.message;
    error.hidden = false;
  }
}

function pathItem(item, done, key) {
  const id = `${key}:${item.title}`;
  const meta = item.difficulty
    ? `<span class="difficulty ${escapeHtml(item.difficulty.toLowerCase())}">${escapeHtml(item.difficulty)}</span>`
    : `<span class="tag">${escapeHtml(item.kind)}</span>`;
  const title = item.link && safeUrl(item.link)
    ? `<a href="${escapeHtml(safeUrl(item.link))}" target="_blank" rel="noreferrer">${escapeHtml(item.title)}</a>`
    : escapeHtml(item.title);
  const extra = [
    item.trending ? '<span class="trend-pill">Trending</span>' : "",
    item.company_count > 1 ? `<span class="muted">asked by ${item.company_count} companies</span>` : "",
  ].join(" ");
  return `<label class="path-item"><input type="checkbox" data-id="${escapeHtml(id)}"${done.has(id) ? " checked" : ""}>
    <span>${title}</span>${meta}${extra}</label>`;
}

function renderPath(path, output) {
  const done = readProgress();
  const who = path.company ? `${path.company}, ` : "General path, ";
  const weeks = path.weekly_plan.map((week) => {
    const items = [
      ...week.coding.map((item) => pathItem(item, done, `w${week.week}`)),
      ...week.other.map((item) => pathItem(item, done, `w${week.week}`)),
    ].join("");
    return `<section class="week-card"><h3>Week ${week.week}<span class="muted"> · ${escapeHtml(week.focus)}</span></h3>${items || '<p class="muted">Rest and review.</p>'}</section>`;
  }).join("");
  const mix = path.patterns.map((p) => `<span class="tag">${escapeHtml(p.label)} ${p.share}%</span>`).join("");
  output.innerHTML = `
    <div class="path-summary">
      <strong>${escapeHtml(who)}${escapeHtml(path.level)} · ${path.weeks} weeks × ${path.hours_per_week} h</strong>
      <span>${path.coding_count} coding · ${path.design_count} system design · ${path.behavioral_count} behavioral</span>
    </div>
    <div class="tag-row">${mix}</div>
    <ul class="path-notes">${path.notes.map((n) => `<li>${escapeHtml(n)}</li>`).join("")}</ul>
    ${weeks}`;
  output.querySelectorAll("input[type=checkbox]").forEach((box) => box.addEventListener("change", () => {
    const saved = readProgress();
    if (box.checked) saved.add(box.dataset.id); else saved.delete(box.dataset.id);
    saveProgress(saved);
  }));
}

for (const tab of tabs) {
  tab.addEventListener("click", () => {
    showTab(tab.dataset.tab);
    history.replaceState(null, "", tab.dataset.tab === "questions" ? location.pathname : `#${tab.dataset.tab}`);
  });
}
document.querySelector("#path-button").addEventListener("click", loadPath);

const initialTab = location.hash.slice(1);
if (panels[initialTab]) showTab(initialTab); else loadQuestions();
