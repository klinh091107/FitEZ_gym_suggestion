const GROUP_LABELS = {
  LegsFront: "Legs (front)",
  Posterior: "Glutes & hamstrings",
  hip_mobility: "Hip Mobility"
};

// Copy of the logged-in user's profile. The database holds the real one.
let savedProfile = null;
let metadata = null;
let latestResult = null;
let activeGroup = "All";
let catalogLoaded = false;
let catalogRequest = false;
let routinesLoaded = false;
let routinesRequest = false;
// Progress summary from the server; null until it has loaded.
let progress = null;
let progressSaving = false;

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[character]);
}

function selectedValues(name) {
  return $$(`input[name="${name}"]:checked`).map((input) => input.value);
}

function collectProfile() {
  return {
    height_cm: Number($("#height").value),
    weight_kg: Number($("#weight").value),
    age: Number($("#age").value),
    bmi_standard: $("#bmi-standard").value,
    level: $("input[name='level']:checked")?.value,
    goals: selectedValues("goals"),
    equipment: selectedValues("equipment"),
    focus_muscles: selectedValues("focus_muscles"),
    has_pullup_bar: $("#pullup-bar").checked,
    session_min: Number($("#minutes").value),
    sessions_per_day: Number($("#sessions").value),
    days_per_week: Number($("#days").value),
    include_stretch: $("#include-stretch").checked,
    include_hip_mobility: $("#include-hip-mobility").checked
  };
}

// Empty for users. "/admin" in User Preview, where nothing is saved to the database.
const API_BASE = $("meta[name='api-base']")?.content || "";

// All API calls go through here: it adds the CSRF token and handles expired logins.
async function apiFetch(url, options = {}) {
  const headers = { ...options.headers, "X-CSRF-Token": $("meta[name='csrf-token']").content };
  const response = await fetch(API_BASE + url, { ...options, headers });
  if (response.status === 401 || response.status === 403) {
    window.location.assign("/login");
    throw new Error("Please log in again.");
  }
  return response;
}

// Save the profile to the user's account. Returns true on success.
async function saveProfile(profile) {
  try {
    const response = await apiFetch(`/api/profile?date=${localDate()}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(profile)
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not save your profile.");
    savedProfile = data.profile;
    return true;
  } catch (error) {
    showError(error.message || "Could not save your profile.");
    return false;
  }
}

function setCheckedValues(name, values) {
  $$("input[name=\"" + name + "\"]").forEach((input) => {
    input.checked = values.includes(input.value);
  });
  updateChoiceStyles();
}

function fillForm(profile) {
  $("#height").value = profile.height_cm ?? "";
  $("#weight").value = profile.weight_kg ?? "";
  $("#age").value = profile.age ?? "";
  $("#bmi-standard").value = profile.bmi_standard ?? "asian";

  const level = profile.level;
  const radio = $(`input[name="level"][value="${level}"]`);
  if (radio) radio.checked = true;

  // One goal only. Profiles saved earlier may list several, so show the first.
  setCheckedValues("goals", (profile.goals ?? []).slice(0, 1));
  setCheckedValues("equipment", profile.equipment ?? []);
  setCheckedValues("focus_muscles", profile.focus_muscles ?? []);

  $("#pullup-bar").checked = Boolean(profile.has_pullup_bar);
  $("#days").value = profile.days_per_week ?? 3;
  $("#minutes").value = profile.session_min ?? 45;
  $("#sessions").value = profile.sessions_per_day ?? 1;
  $("#include-stretch").checked = profile.include_stretch !== false;
  $("#include-hip-mobility").checked = Boolean(profile.include_hip_mobility);

  updateRangeLabels();
  updateChoiceStyles();
  updateChooseAllState();
  updateHipMobilityOption();
  updateBmiPreview();
}

function updateChoiceStyles() {
  $$(".choice-card").forEach((card) => {
    card.classList.toggle("selected", $("input", card).checked);
  });
  $$(".select-pill").forEach((pill) => {
    pill.classList.toggle("selected", $("input", pill).checked);
  });
}

function updateRangeLabels() {
  $("#days-value").textContent = `${$("#days").value} day${$("#days").value === "1" ? "" : "s"} / week`;
  $("#minutes-value").textContent = `${$("#minutes").value} min`;
  $("#sessions-value").textContent = `${$("#sessions").value} session${$("#sessions").value === "1" ? "" : "s"}`;
  updateHipMobilityOption();
}

function calculateBmi(height, weight, standard = "asian") {
  if (!height || !weight || height <= 0) return null;

  const bmi = Math.round((weight / ((height / 100) ** 2)) * 10) / 10;
  let label = "Obese";
  if (bmi < 18.5) {
    label = "Underweight";
  } else if (standard === "asian" && bmi < 23) {
    label = "Normal";
  } else if (standard === "european" && bmi < 25) {
    label = "Normal";
  } else if (standard === "asian" && bmi < 25) {
    label = "Overweight";
  } else if (standard === "european" && bmi < 30) {
    label = "Overweight";
  }
  return { bmi, label };
}

function updateBmiPreview() {
  const standard = $("#bmi-standard").value;
  const bmi = calculateBmi(Number($("#height").value), Number($("#weight").value), standard);
  const standardLabel = standard === "asian" ? "Asian" : "European";
  $("#bmi-preview").textContent = bmi
    ? `Estimated BMI: ${bmi.bmi} · ${bmi.label} (${standardLabel} standard)`
    : "Enter your height and weight to calculate BMI.";
}

function updateHeaderSummary(profile) {
  if (!profile) {
    $("#summary-text").textContent = "Set up your profile";
    return;
  }
  const standard = profile.bmi_standard ?? "asian";
  const bmi = calculateBmi(Number(profile.height_cm), Number(profile.weight_kg), standard);
  const firstGoal = (profile.goals || [])[0]?.replaceAll("_", " ") || "Profile saved";
  $("#summary-text").textContent = bmi ? `BMI ${bmi.bmi} · ${firstGoal}` : "Profile saved";
}

function updateChooseAllState() {
  const equipmentInputs = $$("input[name='equipment']");
  let allSelected = equipmentInputs.length > 0;
  for (const input of equipmentInputs) {
    if (!input.checked) allSelected = false;
  }
  $("#choose-all-equipment").checked = allSelected && $("#pullup-bar").checked;
}

function chooseAllEquipment() {
  const checked = $("#choose-all-equipment").checked;
  $$("input[name='equipment']").forEach((input) => { input.checked = checked; });
  $("#pullup-bar").checked = checked;
  updateChoiceStyles();
}

function updateHipMobilityOption() {
  const sessionMinutes = Number($("#minutes").value);
  const option = $("#hip-mobility-option");
  const available = sessionMinutes > 10;
  option.classList.toggle("hidden", !available);
  if (!available) $("#include-hip-mobility").checked = false;
}

function setLoading(loading) {
  $("#loading-state").classList.toggle("hidden", !loading);
}

function showError(message) {
  const banner = $("#error-banner");
  banner.textContent = message;
  banner.classList.remove("hidden");
}

function hideError() {
  $("#error-banner").classList.add("hidden");
}

async function loadMetadata() {
  const response = await apiFetch("/api/metadata");
  if (!response.ok) throw new Error("Could not load exercise metadata. Refresh the page to try again.");

  metadata = await response.json();
  $("#dataset-count").textContent = metadata.stats.total;
  renderGroupFilters();
  renderProgressionOptions();
  renderCatalogGroupOptions();
}

function renderGroupFilters() {
  const container = $("#group-filters");
  const names = ["All", ...metadata.main_groups];
  container.innerHTML = names.map((group) => {
    const label = group === "All" ? "Today Plan" : (GROUP_LABELS[group] || group);
    return `<button class="filter-chip ${group === activeGroup ? "active" : ""}" data-group="${escapeHtml(group)}">${escapeHtml(label)}</button>`;
  }).join("");

  $$('button[data-group]', container).forEach((button) => {
    button.addEventListener("click", () => {
      activeGroup = button.dataset.group;
      renderGroupFilters();
      renderRecommendations();
    });
  });
}

function renderProgressionOptions() {
  const options = $("#progression-options");
  options.innerHTML = metadata.progression_nodes.map((node) =>
    `<option value="${escapeHtml(node.name)}">${escapeHtml(node.equipment)} · ${escapeHtml(node.level)}</option>`
  ).join("");
}

function renderCatalogGroupOptions() {
  const select = $("#catalog-group");
  let options = '<option value="all">All groups</option>';
  for (const group of metadata.groups) {
    const label = GROUP_LABELS[group] || group;
    options += `<option value="${escapeHtml(group)}">${escapeHtml(label)}</option>`;
  }
  select.innerHTML = options;
}

function clearResults() {
  latestResult = null;
  activeGroup = "All";
  $("#recommendation-count").textContent = "TOP PICKS";
  $("#recommendation-grid").innerHTML = `<div class="empty-state"><span class="empty-icon">✳</span><h3>Your exercises will appear here</h3><p>Exercises matched to your profile will show here.</p></div>`;
  $("#schedule-days").textContent = "—";
  $("#schedule-exercises").textContent = "—";
  $("#schedule-minutes").textContent = "—";
  $("#week-muscle-groups").innerHTML = "";
  $("#schedule-list").innerHTML = `<div class="empty-state"><span class="empty-icon">▦</span><h3>Your training plan is waiting</h3><p>Your training days will show here.</p></div>`;
  $("#today-session-bar").classList.add("hidden");
  renderGroupFilters();
}

// Check one number field against its min/max. Shows or clears the warning under it.
function validateNumberField(input) {
  const value = input.value.trim();
  const min = Number(input.min);
  const max = Number(input.max);
  const label = input.closest("label");
  const unit = label.querySelector("span").textContent.trim();
  let message = "";
  if (value === "" || Number.isNaN(Number(value))) {
    message = "Please enter a number.";
  } else if (Number(value) < min || Number(value) > max) {
    message = `Must be between ${min} and ${max} ${unit}.`;
  }
  const warning = label.querySelector(".field-error");
  warning.textContent = message;
  warning.classList.toggle("hidden", !message);
  input.classList.toggle("invalid", Boolean(message));
  input.setAttribute("aria-invalid", message ? "true" : "false");
  return !message;
}

function validateProfileFields() {
  // Check every field (no early exit) so all warnings show at once.
  const results = ["#height", "#weight", "#age"].map((selector) => validateNumberField($(selector)));
  return results.every(Boolean);
}

async function saveProfileForm(event) {
  event.preventDefault();
  hideError();
  $("#profile-save-status").classList.add("hidden");
  const fieldsValid = validateProfileFields();
  $("#profile-invalid-status").classList.toggle("hidden", fieldsValid);
  if (!fieldsValid) {
    $("#profile-form .invalid")?.focus();
    return;
  }

  const profile = collectProfile();
  if (!profile.level) {
    showError("Please select your level.");
    return;
  }
  if (profile.goals.length !== 1) {
    showError("Please select a training goal.");
    return;
  }
  if (profile.focus_muscles.length >= $$('input[name="focus_muscles"]').length) {
    showError("Focus muscles cannot include every group. Leave some out, or select none.");
    return;
  }
  if (!(await saveProfile(profile))) return;

  clearResults();
  loadProgress();
  updateHeaderSummary(savedProfile);
  $("#profile-save-status").classList.remove("hidden");
  switchTab("today-exercise");
  // Saving a profile builds today's picks and the weekly plan straight away.
  await generatePlan();
}

async function generatePlan() {
  hideError();
  if (!savedProfile) {
    switchTab("profile");
    showError("Please complete and save your profile to get your exercises.");
    return;
  }

  setLoading(true);
  try {
    // The server builds the plan from the profile stored for this account.
    const response = await apiFetch("/api/recommend", { method: "POST" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Unable to generate your workout plan.");

    latestResult = data;
    activeGroup = "All";
    renderGroupFilters();
    renderRecommendations();
    renderSchedule();
    updateHeaderSummary(data.profile);
    announcePlan();
  } catch (error) {
    showError(`${error.message || "Something went wrong."} Reload the page to try again.`);
  } finally {
    setLoading(false);
  }
}

// Admin User Preview listens for these two events to show its comparison tables.
function announcePlan() {
  document.dispatchEvent(new CustomEvent("plan-ready"));
}

// The picture of the exercise's primary muscle. Without one, the card keeps its group colour.
// The primary_muscle column from the exercise data, capitalised; falls back to the group.
function muscleLabel(exercise) {
  const muscle = String(exercise.primary_muscle || "").trim();
  if (!muscle) return GROUP_LABELS[exercise.group] || exercise.group;
  return muscle.charAt(0).toUpperCase() + muscle.slice(1);
}

function exerciseVisual(exercise, index, groupLabel) {
  const number = `<span class="visual-index">${String(index + 1).padStart(2, "0")}</span>`;
  const muscle = String(exercise.primary_muscle || "").toLowerCase();
  const image = metadata?.muscle_images?.[muscle];
  if (image) {
    return `<div class="exercise-visual has-image">${number}<img src="${escapeHtml(image)}" alt="${escapeHtml(exercise.primary_muscle)} muscle"></div>`;
  }
  return `<div class="exercise-visual group-${escapeHtml(exercise.group)}">${number}<span class="visual-group">${escapeHtml(groupLabel)}</span></div>`;
}

// "3 sets × 0.75 min + 2 rests × 1.5 min = 5.25 min". No rest follows the last set.
function timeLabel(exercise) {
  if (!(exercise.sets > 1)) return `${exercise.time_min} min`;
  const rests = exercise.sets - 1;
  return `${exercise.sets} sets × ${exercise.duration_min} min + ${rests} rests × ${exercise.rest_between_sets_min} min = ${exercise.time_min} min`;
}

function restNote() {
  return "Rest between sets follows your training goal. No rest is counted after the last set of an exercise.";
}

// Warm-up or cool-down list. kind is "warmup" or "cooldown".
function supportBlock(kind, title, exercises) {
  if (!exercises.length) return "";
  const rows = exercises.map((exercise) => `<p>${escapeHtml(exercise.name)} · ${exercise.time_min} min</p>`).join("");
  return `<div class="${kind}-block"><div class="${kind}-title">✦ ${title}</div>${rows}</div>`;
}

// Total session time split into its four parts. The bar widths follow the minutes.
function timeCard(times, note = "") {
  const parts = [
    ["warmup", "Warm-up", times.warm_up_minutes],
    ["exercise", "Exercise", times.execution_minutes],
    ["rest", "Rest", times.rest_minutes],
    ["cooldown", "Cool-down", times.cool_down_minutes]
  ];
  const bar = parts.filter(([, , minutes]) => minutes > 0)
    .map(([kind, , minutes]) => `<span class="time-${kind}" style="flex-grow:${minutes}"></span>`).join("");
  const legend = parts
    .map(([kind, label, minutes]) => `<li class="time-${kind}"><small>${label}</small><strong>${minutes} min</strong></li>`).join("");
  return `<section class="time-card">
    <header><h3>Estimated workout time</h3><span class="time-pill">${times.total_minutes} min</span></header>
    <p class="time-total"><strong>${times.total_minutes}</strong> minutes</p>
    <div class="time-bar" aria-hidden="true">${bar}</div>
    <ul class="time-legend">${legend}</ul>
    ${note ? `<p class="time-note"><span aria-hidden="true">ⓘ</span> ${note}</p>` : ""}
  </section>`;
}

function doneButton(slot, name, label = "Done") {
  return `<button class="done-button" type="button" data-slot="${escapeHtml(slot)}" data-name="${escapeHtml(name)}" aria-pressed="false" aria-label="Done: ${escapeHtml(name)}" disabled><span class="done-box"></span>${label}</button>`;
}

function localDate() {
  const now = new Date();
  const pad = (value) => String(value).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

// Today shows what was done today anywhere; a plan day shows its ticks for this week.
function isDone(slot, name) {
  return progress.completions.some((item) => item.name === name
    && (slot === "today" ? item.date === progress.today : item.slot === slot));
}

// The exercises that "Complete session" ticks for a slot.
function sessionNames(slot) {
  if (!latestResult) return [];
  if (slot === "today") return latestResult.top_k.map((exercise) => exercise.name);
  const day = latestResult.schedule.find((entry) => entry.day === slot);
  return day ? [...day.exercises, ...day.hip_mobility].map((exercise) => exercise.name) : [];
}

// Update ticks in place, so open "How to perform" sections stay open.
function syncProgress() {
  $$(".done-button").forEach((button) => {
    const done = progress !== null && isDone(button.dataset.slot, button.dataset.name);
    button.disabled = progress === null || progressSaving;
    button.setAttribute("aria-pressed", String(done));
    button.closest(".exercise-card, .day-exercise, .progression-step").classList.toggle("is-done", done);
  });

  $$(".complete-button").forEach((button) => {
    const names = sessionNames(button.dataset.slot);
    const complete = progress !== null && names.length > 0
      && names.every((name) => isDone(button.dataset.slot, name));
    button.disabled = progress === null || progressSaving || names.length === 0;
    button.classList.toggle("is-complete", complete);
    button.textContent = complete ? "✓ Session complete · Undo" : "Complete session";
  });

  const todayNames = sessionNames("today");
  const showBar = activeGroup === "All" && todayNames.length > 0;
  $("#today-session-bar").classList.toggle("hidden", !showBar);
  if (showBar && progress) {
    const count = todayNames.filter((name) => isDone("today", name)).length;
    $("#today-session-status").textContent = `${count}/${todayNames.length} done today`;
    // One or more done exercises are kept, and the next plan works other muscle groups.
    const newPlan = $("#today-new-plan-button");
    newPlan.classList.toggle("hidden", count === 0);
    newPlan.disabled = progressSaving;
  }

  $$(".progression-step").forEach((step) => {
    const status = progress?.node_status[step.dataset.name];
    step.classList.remove("status-mastered", "status-next", "status-locked");
    if (status) step.classList.add(`status-${status}`);
    $(".step-status", step).textContent = { mastered: "✓ Mastered", next: "Next", locked: "Locked" }[status] || "";
  });

  renderFamilyProgress();
  renderTracker();
}

function renderTracker() {
  if (!progress) return;
  const tracker = progress.tracker;
  const goal = tracker.weekly_goal;
  const count = tracker.week_count;
  const plural = (number) => `session${number === 1 ? "" : "s"}`;

  $("#goal-count").textContent = goal ? `${count} / ${goal} ${plural(goal)}` : `${count} ${plural(count)}`;
  $("#goal-bar").max = goal || 1;
  $("#goal-bar").value = goal ? Math.min(count, goal) : 0;
  let note = "Save your profile to set a weekly goal.";
  if (goal) {
    note = count >= goal
      ? "Weekly goal reached. Great work!"
      : `${goal - count} more ${plural(goal - count)} to reach your goal. The goal follows the training days in your Profile.`;
  }
  // A week already completed keeps its goal when the Profile goal changes.
  if (goal && goal !== tracker.profile_goal) {
    note = `Weekly goal reached. Your new goal of ${tracker.profile_goal} ${plural(tracker.profile_goal)} starts next week.`;
    if (count < goal) note = `${goal - count} more ${plural(goal - count)} to reach this week's goal. Your new goal starts next week.`;
  }
  $("#goal-note").textContent = note;

  // The flame lights up once this week's goal is reached.
  const streak = tracker.streak_weeks;
  const reached = Boolean(goal) && count >= goal;
  $("#streak-card").classList.toggle("is-lit", reached);
  $("#streak-count").textContent = `${streak} week streak`;
  let streakNote = "Reach your weekly goal to start a streak.";
  if (reached) streakNote = "This week is done. Reach your goal next week to keep the streak going.";
  else if (streak) streakNote = "Reach this week's goal before Sunday ends to keep your streak.";
  $("#streak-note").textContent = streakNote;

  const today = new Date(`${progress.today}T00:00:00`);
  $("#tracker-month").textContent = tracker.month_count;
  $("#tracker-year").textContent = tracker.year_count;
  $("#tracker-month-label").textContent = `sessions in ${today.toLocaleDateString("en-GB", { month: "long" })}`;
  $("#tracker-year-label").textContent = `sessions in ${today.getFullYear()}`;

  $("#week-session-list").innerHTML = tracker.week_sessions.length
    ? tracker.week_sessions.map(sessionCard).join("")
    : `<div class="empty-state"><span class="empty-icon">▦</span><h3>No sessions yet this week</h3><p>Tick an exercise as done and it will show here.</p></div>`;
}

function sessionCard(session) {
  const date = new Date(`${session.date}T00:00:00`)
    .toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "short" });
  const source = session.slot === "today" ? "Today Exercise" : `Weekly plan · ${session.slot}`;
  const total = session.exercises.length;
  const rows = session.exercises.map((exercise, index) =>
    `<div class="day-exercise"><span class="day-index">${index + 1}</span><div><strong>${escapeHtml(exercise.name)}</strong><small>${escapeHtml(exercise.primary_muscle)}</small></div></div>`
  ).join("");
  return `<article class="day-card"><header class="day-header"><h3>${escapeHtml(date)}</h3><span>${total} EXERCISE${total === 1 ? "" : "S"}</span></header><div class="day-body"><p class="session-source">${escapeHtml(source)}</p>${rows}</div></article>`;
}

function renderFamilyProgress() {
  if (!progress) return;
  $("#next-up-list").innerHTML = progress.next_up.length
    ? progress.next_up.map((item) => `<button class="next-up-card" type="button" data-target="${escapeHtml(item.name)}"><small>${escapeHtml(item.family)}</small><strong>${escapeHtml(item.name)}</strong><span>${escapeHtml(item.level)} · ${escapeHtml(item.equipment)} · See path →</span></button>`).join("")
    : `<p class="muted-copy">No next step matches your equipment right now.</p>`;

  $("#family-list").innerHTML = progress.families.map((family) =>
    `<div class="family-row"><strong>${escapeHtml(family.label)}</strong><progress max="100" value="${family.percent}" aria-label="${escapeHtml(family.label)}"></progress><span>${family.percent}% · ${family.mastered}/${family.total}</span></div>`
  ).join("");
}

async function loadProgress() {
  try {
    const response = await apiFetch(`/api/progress?date=${localDate()}`);
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not load your progress.");
    progress = data;
    syncProgress();
  } catch (error) {
    showError(error.message || "Could not load your progress.");
  }
}

async function saveDone(slot, names, done) {
  if (progressSaving) return;
  hideError();
  progressSaving = true;
  syncProgress();
  try {
    const response = await apiFetch("/api/progress", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ date: localDate(), slot, exercises: names, done })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not save your progress.");
    progress = data;
  } catch (error) {
    showError(error.message || "Could not save your progress.");
  } finally {
    progressSaving = false;
    syncProgress();
  }
}

function handleDoneClick(event) {
  if (event.target.closest("#today-new-plan-button")) {
    if (!progressSaving) generatePlan();
    return;
  }
  const button = event.target.closest(".done-button, .complete-button");
  if (!button || !progress) return;
  const slot = button.dataset.slot;
  if (button.classList.contains("done-button")) {
    saveDone(slot, [button.dataset.name], button.getAttribute("aria-pressed") !== "true");
  } else {
    const completing = !button.classList.contains("is-complete");
    saveDone(slot, sessionNames(slot), completing).then(() => {
      // Finishing today's session loads a fresh plan instead of keeping the ticked exercises.
      if (slot === "today" && completing && !progressSaving && sessionNames("today").every((name) => isDone("today", name))) generatePlan();
    });
  }
}

function exerciseCard(exercise, index, featured = false) {
  const groupLabel = GROUP_LABELS[exercise.group] || exercise.group;
  const steps = (exercise.step_list || []).map((step) => `<li>${escapeHtml(step)}</li>`).join("");
  const description = `${muscleLabel(exercise)} · ${exercise.mechanic || "Exercise"} movement`;
  return `<article class="exercise-card ${featured ? "featured" : ""}">
    ${exerciseVisual(exercise, index, groupLabel)}
    <div class="exercise-content"><div class="exercise-topline"><span class="mini-tag">${escapeHtml(exercise.level)}</span><span class="mini-tag">${escapeHtml(exercise.category)}</span><span class="score-tag">${exercise.score ?? ""} PTS</span>${exercise.beginner_bonus ? '<span class="bonus-tag">BEGINNER +1</span>' : ""}</div>
    <h3>${escapeHtml(exercise.name)}</h3><p class="exercise-desc">${escapeHtml(description)}</p>
    <div class="exercise-meta"><span class="meta-chip">◷ ${timeLabel(exercise)}</span><span class="meta-chip">▣ ${escapeHtml(exercise.equipment)}</span><span class="meta-chip">${escapeHtml(exercise.primary_muscle)}</span></div>
    ${doneButton("today", exercise.name)}
    ${steps ? `<details class="exercise-details"><summary>How to perform</summary><ol>${steps}</ol></details>` : ""}</div>
  </article>`;
}

function renderRecommendations() {
  const grid = $("#recommendation-grid");
  if (!latestResult) return;

  let exercises = latestResult.top_k;
  if (activeGroup !== "All") exercises = latestResult.by_group[activeGroup] || [];
  // Only Today Plan has a warm-up, a cool-down and a total; a group lists alternatives.
  const today = activeGroup === "All" ? latestResult.today : null;
  $("#today-time").innerHTML = today ? timeCard(today, restNote()) : `<p class="rest-callout">${restNote()}</p>`;
  const timeText = today ? ` · ${today.total_minutes}/${latestResult.today_minutes} MIN` : "";
  $("#recommendation-count").textContent = `${exercises.length} ${activeGroup === "All" ? "TOP PICKS" : "IN GROUP"}${timeText}`;
  $("#today-warm-up").innerHTML = today ? supportBlock("warmup", "WARM-UP", today.warm_up) : "";
  $("#today-cool-down").innerHTML = today ? supportBlock("cooldown", "COOL-DOWN", today.cool_down) : "";

  if (!exercises.length) {
    grid.innerHTML = `<div class="empty-state"><span class="empty-icon">✳</span><h3>No matches in this group</h3><p>Try another group, add more equipment or increase your minutes per session.</p></div>`;
    syncProgress();
    return;
  }
  grid.innerHTML = exercises.map((exercise, index) => exerciseCard(exercise, index, index === 0)).join("");
  syncProgress();
}

function renderProgression(progression) {
  $("#progression-note").textContent = progression.note;
  const container = $("#progression-track");
  if (!progression.path.length) {
    container.innerHTML = `<div class="empty-state slim"><span class="empty-icon">↗</span><h3>No progression path found</h3><p>Try another target exercise from the search list.</p></div>`;
    return;
  }

  let markup = "";
  progression.path.forEach((exercise, index) => {
    markup += `<article class="progression-step ${index === 0 ? "start" : ""}" data-name="${escapeHtml(exercise.name)}"><span class="step-number">STEP ${String(index + 1).padStart(2, "0")}</span><span class="step-status"></span><h3>${escapeHtml(exercise.name)}</h3><p>Equipment: <strong>${escapeHtml(exercise.equipment)}</strong></p><p>Primary muscle: ${escapeHtml(muscleLabel(exercise))}</p><span class="step-level">${escapeHtml(exercise.level)}</span>${doneButton("today", exercise.name, "Done today")}</article>`;
    if (index < progression.path.length - 1) markup += `<span class="step-arrow">→</span>`;
  });
  container.innerHTML = markup;
  syncProgress();
}

async function findProgression() {
  const target = $("#target-exercise").value.trim();
  const note = $("#progression-note");
  const container = $("#progression-track");
  if (!target) {
    note.textContent = "Please choose a target exercise first.";
    return;
  }

  const button = $("#find-progression-button");
  button.disabled = true;
  button.classList.add("is-loading");
  note.textContent = "Finding the shortest progression path…";

  try {
    const response = await apiFetch(`/api/progression?target=${encodeURIComponent(target)}`);
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not find a progression path.");
    renderProgression(data);
    document.dispatchEvent(new CustomEvent("progression-found", { detail: data.target }));
  } catch (error) {
    note.textContent = error.message || "Something went wrong. Please try again.";
    container.innerHTML = `<div class="empty-state slim"><span class="empty-icon">↗</span><h3>Could not find a path</h3><p>Choose an exercise from the suggestion list and try again.</p></div>`;
  } finally {
    button.disabled = false;
    button.classList.remove("is-loading");
  }
}

// The different primary muscles (the primary_muscle column) the main exercises train.
function muscleGroups(exercises) {
  const groups = new Set(
    exercises
      .filter((exercise) => exercise.group !== "Cardio" && exercise.primary_muscle)
      .map((exercise) => String(exercise.primary_muscle).toLowerCase())
  );
  return [...groups];
}

function muscleGroupsBlock(title, exercises) {
  const groups = muscleGroups(exercises);
  const chips = groups.map((group) => `<span>${escapeHtml(group)}</span>`).join("");
  return `<div class="muscle-groups"><p>${title} · ${groups.length} muscle${groups.length === 1 ? "" : "s"}</p><div>${chips}</div></div>`;
}

let activeScheduleDay = null;

function renderSchedule() {
  if (!latestResult) return;
  const days = latestResult.schedule;
  let totalExercises = 0;
  let totalMinutes = 0;

  days.forEach((day) => {
    totalExercises += day.exercises.length + day.warm_up.length + day.cool_down.length + day.hip_mobility.length;
    // Warm-up, exercise sets, rest and cool-down.
    totalMinutes += day.total_minutes;
  });

  $("#schedule-days").textContent = days.length;
  $("#schedule-exercises").textContent = totalExercises;
  $("#schedule-minutes").textContent = totalMinutes;
  $("#week-muscle-groups").innerHTML = days.length
    ? muscleGroupsBlock("THIS WEEK", days.flatMap((day) => day.exercises))
    : "";

  $("#plan-rest-note").textContent = restNote();

  const mobilityChoice = savedProfile && savedProfile.include_hip_mobility;
  $("#plan-mobility-note").textContent = mobilityChoice
    ? "Hip Mobility is included in each training day."
    : "Hip Mobility is not included. You can turn it on from your Profile settings.";

  const container = $("#schedule-list");
  if (!days.length) {
    container.innerHTML = `<div class="empty-state"><h3>No training days</h3><p>Update your schedule settings and try again.</p></div>`;
    return;
  }

  if (!days.some((d) => d.day === activeScheduleDay)) activeScheduleDay = days[0].day;
  const cards = days.map((day) => {
    const warmUpMarkup = supportBlock("warmup", "WARM-UP", day.warm_up);

    // Hip Mobility is listed and counted like any other exercise.
    const sessionExercises = [...day.exercises, ...day.hip_mobility];
    const exerciseMarkup = sessionExercises.map((exercise, index) =>
      `<div class="day-exercise"><span class="day-index">${index + 1}</span><div><strong>${escapeHtml(exercise.name)}</strong><small>${escapeHtml(muscleLabel(exercise))} · ${timeLabel(exercise)} · ${escapeHtml(exercise.equipment)}</small></div>${doneButton(day.day, exercise.name)}</div>`
    ).join("");

    const coolDownMarkup = supportBlock("cooldown", "COOL-DOWN", day.cool_down);

    const warning = day.min_groups_met
      ? ""
      : `<div class="day-warning">Not enough time or eligible exercises to cover 3 groups. This day shows the best available selection.</div>`;

    return `<article class="day-card${day.day === activeScheduleDay ? "" : " hidden"}" data-day="${escapeHtml(day.day)}"><header class="day-header"><h3>${day.day}</h3><span>${day.total_minutes} MIN · ${sessionExercises.length} EXERCISES</span></header><div class="day-body">${timeCard(day)}${warmUpMarkup}${exerciseMarkup || `<p class="muted-copy">No exercises fit the current filters.</p>`}${muscleGroupsBlock(escapeHtml(day.day).toUpperCase(), day.exercises)}${coolDownMarkup}${warning}${sessionExercises.length ? `<button class="complete-button" type="button" data-slot="${escapeHtml(day.day)}">Complete session</button>` : ""}</div></article>`;
  }).join("");
  const tabs = days.map((day) =>
    `<button type="button" class="filter-chip day-tab${day.day === activeScheduleDay ? " active" : ""}" data-day="${escapeHtml(day.day)}">${escapeHtml(day.day)}</button>`
  ).join("");
  container.innerHTML = `<div class="filter-strip day-tabs">${tabs}</div>${cards}`;
  syncProgress();
}

async function loadCatalog() {
  if (catalogRequest) return;
  catalogRequest = true;
  const group = $("#catalog-group").value;
  const level = $("#catalog-level").value;
  const search = $("#catalog-search").value.trim();
  const container = $("#catalog-list");
  container.innerHTML = `<div class="empty-state"><span class="empty-icon">▤</span><h3>Loading exercises</h3><p>Reading the exercise dataset.</p></div>`;

  try {
    const response = await apiFetch(`/api/exercises?group=${encodeURIComponent(group)}&level=${encodeURIComponent(level)}&q=${encodeURIComponent(search)}`);
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not load the exercise library.");
    renderCatalog(data.exercises, data.count);
    catalogLoaded = true;
    // Admin User Preview listens for this to measure the search.
    document.dispatchEvent(new CustomEvent("search-done", { detail: search }));
  } catch (error) {
    container.innerHTML = `<div class="empty-state"><h3>Could not load exercises</h3><p>${escapeHtml(error.message)}</p></div>`;
  } finally {
    catalogRequest = false;
  }
}

function renderCatalog(exercises, count) {
  $("#all-exercise-count").textContent = `${count} EXERCISES`;
  const container = $("#catalog-list");
  if (count === 0) {
    container.innerHTML = `<div class="empty-state"><h3>No exercises found</h3><p>Try another group or experience level.</p></div>`;
    return;
  }

  const groupedExercises = {};
  for (const group of metadata.groups) groupedExercises[group] = [];
  for (const exercise of exercises) {
    if (!groupedExercises[exercise.group]) groupedExercises[exercise.group] = [];
    groupedExercises[exercise.group].push(exercise);
  }

  let markup = "";
  for (const group of metadata.groups) {
    const groupExercises = groupedExercises[group] || [];
    if (groupExercises.length === 0) continue;

    const groupLabel = GROUP_LABELS[group] || group;
    markup += `<section class="catalog-group"><header class="catalog-group-heading"><h3>${escapeHtml(groupLabel)}</h3><span>${groupExercises.length} exercises</span></header><div class="catalog-group-items">`;

    for (let index = 0; index < groupExercises.length; index += 1) {
      const exercise = groupExercises[index];
      markup += `<article class="catalog-item">
        <div class="catalog-item-number">${String(index + 1).padStart(3, "0")}</div>
        <div class="catalog-item-main"><h3>${escapeHtml(exercise.name)}</h3><p>${escapeHtml(muscleLabel(exercise))}</p></div>
        <div class="catalog-item-tags"><span>${escapeHtml(exercise.level)}</span><span>${escapeHtml(exercise.equipment)}</span><span>${exercise.duration_min} min${exercise.per_set ? " / set" : ""}</span></div>
      </article>`;
    }
    markup += `</div></section>`;
  }
  container.innerHTML = markup;
}

async function loadWorkoutSets() {
  if (routinesLoaded || routinesRequest) return;
  routinesRequest = true;
  const container = $("#routine-grid");
  container.innerHTML = `<div class="empty-state"><span class="empty-icon">✳</span><h3>Loading quick routines</h3><p>Preparing your short workout sets.</p></div>`;

  try {
    const response = await apiFetch("/api/workout-sets");
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not load quick routines.");
    renderWorkoutSets(data.sets);
    routinesLoaded = true;
  } catch (error) {
    container.innerHTML = `<div class="empty-state"><h3>Could not load routines</h3><p>${escapeHtml(error.message)}</p></div>`;
  } finally {
    routinesRequest = false;
  }
}

function renderWorkoutSets(sets) {
  $("#routine-count").textContent = `${sets.length} ROUTINES`;
  const container = $("#routine-grid");
  let markup = "";

  sets.forEach((routine) => {
    let exerciseMarkup = "";
    routine.exercises.forEach((exercise, exerciseIndex) => {
      const steps = (exercise.step_list || []).map((step) => `<li>${escapeHtml(step)}</li>`).join("");
      exerciseMarkup += `<article class="routine-exercise"><div class="routine-exercise-number">${String(exerciseIndex + 1).padStart(2, "0")}</div><div class="routine-exercise-content"><div class="routine-exercise-heading"><strong>${escapeHtml(exercise.name)}</strong><span>${exercise.duration_min} min</span></div><small>${escapeHtml(muscleLabel(exercise))} · ${escapeHtml(exercise.level)} · ${escapeHtml(exercise.equipment)}</small>${steps ? `<details class="exercise-details"><summary>How to perform</summary><ol>${steps}</ol></details>` : ""}</div></article>`;
    });

    markup += `<article class="routine-card"><div class="routine-card-top"><span class="routine-tag">${escapeHtml(routine.tag)}</span><span class="routine-duration">${routine.duration_min} MIN</span></div><h3>${escapeHtml(routine.title)}</h3><p class="routine-description">${escapeHtml(routine.description)}</p><div class="routine-meta"><span>${escapeHtml(routine.level)}</span><span>${escapeHtml(routine.equipment)}</span></div><div class="routine-exercises">${exerciseMarkup}</div></article>`;
  });

  container.innerHTML = markup;
}

function switchTab(tabName) {
  $$(".nav-tab").forEach((button) => {
    button.classList.toggle("active", button.dataset.tab === tabName);
  });
  $$(".tab-panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${tabName}`);
  });
  // The intro banner belongs to the Profile tab only.
  $("#top").classList.toggle("hidden", tabName !== "profile");
  hideError();
  // Reload on these tabs, in case the date changed while the page was open.
  if (["today-exercise", "schedule", "progression", "tracker"].includes(tabName)) loadProgress();
  if (tabName === "all-exercise" && !catalogLoaded) loadCatalog();
  if (tabName === "quick-routines" && !routinesLoaded) loadWorkoutSets();
}

function setupEvents() {
  $("#profile-form").addEventListener("submit", saveProfileForm);
  $("#find-progression-button").addEventListener("click", findProgression);
  $("#target-exercise").addEventListener("keydown", (event) => {
    if (event.key === "Enter") findProgression();
  });
  $$(".nav-tab").forEach((button) => {
    button.addEventListener("click", () => switchTab(button.dataset.tab));
  });

  ["#days", "#minutes", "#sessions"].forEach((selector) => {
    $(selector).addEventListener("input", updateRangeLabels);
  });
  ["#height", "#weight"].forEach((selector) => {
    $(selector).addEventListener("input", updateBmiPreview);
  });
  $("#bmi-standard").addEventListener("change", updateBmiPreview);
  ["#height", "#weight", "#age"].forEach((selector) => {
    $(selector).addEventListener("input", () => {
      const valid = validateNumberField($(selector));
      // Hide the "Invalid input" note near Save once every field is fixed.
      if (valid && $$("#profile-form .invalid").length === 0) {
        $("#profile-invalid-status").classList.add("hidden");
      }
    });
  });

  $("#profile-form").addEventListener("change", () => {
    updateChoiceStyles();
    updateChooseAllState();
  });
  $("#choose-all-equipment").addEventListener("change", chooseAllEquipment);

  $("#include-stretch").addEventListener("change", async () => {
    if (!savedProfile) return;
    const toggle = $("#include-stretch");
    toggle.disabled = true;
    const profile = { ...savedProfile, include_stretch: toggle.checked };
    if (!(await saveProfile(profile))) {
      toggle.checked = !toggle.checked;
    } else {
      await generatePlan();
    }
    toggle.disabled = false;
  });
  $("#catalog-group").addEventListener("change", loadCatalog);
  $("#catalog-level").addEventListener("change", loadCatalog);
  $("#catalog-search").addEventListener("input", () => {
    // If a request is still running, try again right after it.
    if (catalogRequest) { setTimeout(loadCatalog, 150); return; }
    loadCatalog();
  });
  $("#recommendation-grid").addEventListener("click", handleDoneClick);
  $("#today-session-bar").addEventListener("click", handleDoneClick);
  $("#schedule-list").addEventListener("click", handleDoneClick);
  $("#schedule-list").addEventListener("click", (event) => {
    const tab = event.target.closest(".day-tab");
    if (!tab) return;
    activeScheduleDay = tab.dataset.day;
    document.querySelectorAll("#schedule-list .day-tab").forEach((t) => t.classList.toggle("active", t === tab));
    document.querySelectorAll("#schedule-list .day-card").forEach((c) => c.classList.toggle("hidden", c.dataset.day !== activeScheduleDay));
  });
  $("#progression-track").addEventListener("click", handleDoneClick);
  $("#next-up-list").addEventListener("click", (event) => {
    const card = event.target.closest(".next-up-card");
    if (!card) return;
    $("#target-exercise").value = card.dataset.target;
    findProgression();
    $("#tab-progression").scrollIntoView();
  });
}

async function initialise() {
  setupEvents();
  updateRangeLabels();
  updateBmiPreview();

  try {
    // Remove the old browser-only profile so it is never shared between accounts.
    localStorage.removeItem("fitez_profile_v1");
    await loadMetadata();
    const response = await apiFetch("/api/profile");
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not load your profile.");
    savedProfile = data.profile;

    if (savedProfile) {
      fillForm(savedProfile);
      updateHeaderSummary(savedProfile);
      switchTab("today-exercise");
      // Plans saved before per-set timing have no "today" part, so build them again.
      if (data.plan?.today) {
        latestResult = data.plan;
        renderRecommendations();
        renderSchedule();
        announcePlan();
      } else {
        await generatePlan();
      }
    } else {
      fillForm({});
      updateHeaderSummary(null);
      switchTab("profile");
    }
  } catch (error) {
    showError(error.message);
  }
}

document.addEventListener("DOMContentLoaded", initialise);
