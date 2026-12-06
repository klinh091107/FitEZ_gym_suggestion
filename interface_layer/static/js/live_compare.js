// Admin User Preview only: measure the algorithms for whatever was just chosen.
// Uses $, escapeHtml and apiFetch from app.js.

// Only the newest request for each box may show its answer.
const latestComparison = {};

function comparisonRow(row, slowest) {
  const time = `${row.time_ms.toFixed(row.time_ms < 1 ? 4 : 2)} ms`;
  const current = row.current ? ' <span class="current-tag">used by app</span>' : "";
  return `<tr class="${row.fastest ? "fastest" : ""}">
    <td><strong>${escapeHtml(row.name)}</strong>${current}<small>${escapeHtml(row.note)}</small><small class="result-line">${escapeHtml(row.result)}</small></td>
    <td class="time-cell"><span>${time}</span><div class="bar"><div class="bar-fill" style="width:${(row.time_ms / slowest) * 100}%"></div></div></td>
    <td>${escapeHtml(row.worst)}</td><td>${escapeHtml(row.average)}</td><td>${escapeHtml(row.space)}</td></tr>`;
}

function comparisonTable(table) {
  const slowest = Math.max(...table.rows.map((row) => row.time_ms));
  return `<article class="compare-card"><h3>${escapeHtml(table.title)}</h3>
    <p>${escapeHtml(table.input)} · median of ${table.repeats} runs after 1 warm-up</p>
    ${table.legend ? `<p class="legend"><strong>Symbols:</strong> ${escapeHtml(table.legend)}</p>` : ""}
    <div class="table-scroll"><table class="live-table">
      <thead><tr><th>Algorithm</th><th>Real time</th><th>Time (worst)</th><th>Time (average)</th><th>Space</th></tr></thead>
      <tbody>${table.rows.map((row) => comparisonRow(row, slowest)).join("")}</tbody>
    </table></div></article>`;
}

async function showComparison(section, query = "") {
  const box = $(`#compare-${section}`);
  const request = (latestComparison[section] || 0) + 1;
  latestComparison[section] = request;
  box.innerHTML = `<article class="compare-card"><p>Measuring algorithms…</p></article>`;
  let markup;
  try {
    const response = await apiFetch(`/api/compare/${section}${query}`);
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not compare the algorithms.");
    markup = data.tables.map(comparisonTable).join("");
  } catch (error) {
    markup = `<article class="compare-card"><p>${escapeHtml(error.message)}</p></article>`;
  }
  if (latestComparison[section] === request) box.innerHTML = markup;
}

// One after the other, so the two measurements do not disturb each other.
document.addEventListener("plan-ready", async () => {
  await showComparison("ranking");
  await showComparison("scheduler");
});

document.addEventListener("search-done", (event) => {
  if (event.detail) showComparison("search", `?q=${encodeURIComponent(event.detail)}`);
  else $("#compare-search").innerHTML = "";
});

document.addEventListener("progression-found", (event) => {
  showComparison("graph", `?target=${encodeURIComponent(event.detail)}`);
});
