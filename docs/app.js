// Web tool for the GIE Foundation plant protein model. Loads the
// precomputed grid (data/<ISO3>/index.json) and one scenario file per
// slider position; draws with Observable Plot. No build step.
import * as Plot from "https://cdn.jsdelivr.net/npm/@observablehq/plot@0.6/+esm";

const COUNTRY = "USA";
const DATA = `data/${COUNTRY}`;
const COLORS = {
  teal: "#329190",
  deepTeal: "#1F6463",
  paleTeal: "#A9D3D2",
  context: "#BDBDBA",
  charcoal: "#4F4F4F",
  muted: "#6B6B69",
  hairline: "#D6D6D3",
  terracotta: "#A8533B",
};
const GROUP_LABELS = {
  rest: "Other plant foods",
  bovine_meat: "Beef",
  pig_meat: "Pork",
  poultry_meat: "Poultry",
  sheep_goat_meat: "Sheep and goat",
  other_meat: "Other meat",
  offals: "Offal",
  animal_fats: "Animal fats",
  dairy: "Dairy",
  eggs: "Eggs",
  aquatic: "Fish and seafood",
  pulses: "Pulses",
  soybeans: "Soybeans",
  groundnuts: "Peanuts",
  tree_nuts: "Tree nuts",
  seeds: "Seeds",
};
const ANIMAL = ["land_animal", "aquatic"];

const state = { share: 5, mix: "current", stopExports: false };
const cache = new Map();
let index;

const label = (group) => GROUP_LABELS[group] ?? group;
const fmt = (value, digits = 0) =>
  value.toLocaleString("en-US", { maximumFractionDigits: digits, minimumFractionDigits: digits });
const signed = (value, digits = 0) => (value > 0 ? "+" : value < 0 ? "−" : "") + fmt(Math.abs(value), digits);

function scenarioId() {
  const share = String(state.share).padStart(3, "0");
  return `share_${share}_${state.mix}${state.stopExports ? "_no_exports" : ""}`;
}

async function loadJson(path) {
  if (!cache.has(path)) {
    cache.set(path, fetch(path).then((response) => {
      if (!response.ok) throw new Error(`Could not load ${path}`);
      return response.json();
    }));
  }
  return cache.get(path);
}

function width(element) {
  return Math.max(280, Math.min(element.clientWidth, 900));
}

function setChart(id, chart) {
  const element = document.getElementById(id);
  element.replaceChildren(chart);
}

function plotStyle() {
  return { fontFamily: "Roboto, 'Helvetica Neue', Arial, sans-serif", fontSize: "13px", color: COLORS.charcoal, background: "transparent" };
}

function headlines(scenario, curve) {
  const baseKcal = index.kcal[`share_000_${state.mix}`];
  const kcal = index.kcal[`share_${String(state.share).padStart(3, "0")}_${state.mix}`];
  const items = [
    [`${signed(curve.cropland_left_over / 1e6, 1)} Mha`, "cropland freed beyond what the substitutes need"],
    [`${fmt(curve.grassland_freed / 1e6)} Mha`, "grazing land freed"],
    [`−${fmt(100 * curve.feed_fall_fraction)} %`, "livestock production (by protein)"],
    [`${signed(kcal - baseKcal)} kcal`, `food energy per person and day (today ${fmt(baseKcal)})`],
  ];
  document.getElementById("headlines").replaceChildren(
    ...items.map(([number, text]) => {
      const box = document.createElement("div");
      box.className = "headline";
      box.innerHTML = `<div class="number">${number}</div><div class="text">${text}</div>`;
      return box;
    }),
  );
}

function compareRows(today, scenario, value, filter) {
  const now = new Map(scenario.map((row) => [row.group, row]));
  return today.filter(filter).flatMap((row) => {
    const order = Math.max(value(row), value(now.get(row.group)));
    return [
      { group: label(row.group), when: "Today", value: value(row), order },
      { group: label(row.group), when: "Scenario", value: value(now.get(row.group)), order },
    ];
  });
}

function groupedBars(id, rows, xLabel) {
  const element = document.getElementById(id);
  const groups = [...new Set(rows.sort((a, b) => b.order - a.order).map((r) => r.group))];
  return setChart(id, Plot.plot({
    width: width(element),
    height: 34 * groups.length + 40,
    marginLeft: 130,
    marginBottom: 48,
    style: plotStyle(),
    x: { label: xLabel, labelAnchor: "center", labelOffset: 38, labelArrow: "none", grid: true, nice: true },
    y: { domain: ["Today", "Scenario"], axis: null },
    fy: { domain: groups, label: null, tickSize: 0 },
    color: { domain: ["Today", "Scenario"], range: [COLORS.context, COLORS.teal] },
    marks: [
      Plot.barX(rows, { x: "value", y: "when", fy: "group", fill: "when" }),
      Plot.ruleX([0], { stroke: COLORS.hairline }),
    ],
  }));
}

function proteinPanel(scenario) {
  const rows = compareRows(index.baseline, scenario.diet, (r) => r.protein, () => true);
  groupedBars("protein-chart", rows, "Protein (g per person per day)");
  const animal = (diet) => diet.filter((r) => ANIMAL.includes(r.category)).reduce((s, r) => s + r.protein, 0);
  const total = index.baseline.reduce((s, r) => s + r.protein, 0);
  document.getElementById("protein-title").textContent =
    `Animal foods supply ${fmt((100 * animal(scenario.diet)) / total)} % of protein, against ${fmt((100 * animal(index.baseline)) / total)} % today`;
}

function substitutesPanel(scenario) {
  const rows = compareRows(index.baseline, scenario.diet, (r) => r.food_t / 1e6, (r) => r.category === "plant_protein");
  groupedBars("substitutes-chart", rows, "Food supply (million tonnes per year)");
  const total = (diet) => diet.filter((r) => r.category === "plant_protein").reduce((s, r) => s + r.food_t, 0);
  const ratio = total(scenario.diet) / total(index.baseline);
  document.getElementById("substitutes-title").textContent =
    `People eat ${fmt(ratio, 1)} × today's tonnage of protein-rich plant foods`;
}

function livestockPanel(scenario, curve) {
  const element = document.getElementById("livestock-chart");
  const rows = scenario.animals
    .filter((r) => index.animal_production[r.group] > 0)
    .map((r) => ({ group: label(r.group), change: (100 * r.change_t) / index.animal_production[r.group] }))
    .sort((a, b) => a.change - b.change);
  setChart("livestock-chart", Plot.plot({
    width: width(element),
    height: 30 * rows.length + 50,
    marginLeft: 130,
    marginBottom: 48,
    style: plotStyle(),
    x: { label: "Change in domestic production (%)", labelAnchor: "center", labelOffset: 38, labelArrow: "none", domain: [-100, 0], grid: true },
    y: { domain: rows.map((r) => r.group), label: null, tickSize: 0 },
    marks: [
      Plot.barX(rows, { x: "change", y: "group", fill: COLORS.teal }),
      Plot.ruleX([0], { stroke: COLORS.hairline }),
    ],
  }));
  document.getElementById("livestock-title").textContent =
    `Livestock production falls by ${fmt(100 * curve.feed_fall_fraction)} % (by protein)`;
  document.getElementById("feed-note").textContent =
    `Feed use falls by the same share. Exports ${state.stopExports ? "stop completely" : "stay at today's level"}; imports fall with demand.`;
}

function landPanel(scenario, curve) {
  const element = document.getElementById("land-chart");
  const points = index.curves.filter((c) => c.mix === state.mix && c.stop_exports === state.stopExports);
  const series = [
    ["cropland_freed", "Freed", COLORS.context],
    ["cropland_needed", "Needed", COLORS.paleTeal],
    ["cropland_left_over", "Left over", COLORS.teal],
  ];
  const lines = series.flatMap(([key, name, color]) =>
    points.map((p) => ({ share: p.share, value: p[key] / 1e6, name, color })));
  const current = lines.filter((l) => l.share === state.share);
  const ends = lines.filter((l) => l.share === 100);
  const [needed, leftOver] = ["Needed", "Left over"].map((n) => ends.find((e) => e.name === n));
  needed.dy = needed.value >= leftOver.value ? -7 : 7;
  leftOver.dy = -needed.dy;
  setChart("land-chart", Plot.plot({
    width: width(element),
    height: 300,
    marginRight: 70,
    marginTop: 30,
    marginBottom: 48,
    style: plotStyle(),
    x: { label: "Animal protein replaced (%)", labelAnchor: "center", labelOffset: 38, labelArrow: "none", domain: [0, 100] },
    y: { label: "Cropland (Mha)", labelArrow: "none", grid: true, nice: true },
    marks: [
      Plot.line(lines, { x: "share", y: "value", z: "name", stroke: "color", strokeWidth: 2 }),
      Plot.dot(current, { x: "share", y: "value", fill: "color", r: 5 }),
      Plot.text(ends.filter((e) => (e.dy ?? 0) <= 0), { x: "share", y: "value", text: "name", fill: "color", textAnchor: "start", dx: 6, dy: -7, lineAnchor: "middle" }),
      Plot.text(ends.filter((e) => (e.dy ?? 0) > 0), { x: "share", y: "value", text: "name", fill: "color", textAnchor: "start", dx: 6, dy: 7 }),
      Plot.ruleY([0], { stroke: COLORS.hairline }),
    ],
  }));
  document.getElementById("land-title").textContent =
    `${fmt(curve.cropland_freed / 1e6, 1)} Mha of cropland freed, ${fmt(curve.cropland_needed / 1e6, 1)} Mha needed for the substitutes`;
  freedPanel(scenario, curve);
}

function itemLabel(item) {
  const meal = item.match(/^Cake of (.+)$/i);
  const name = meal ? `${meal[1]} for meal` : item;
  const plain = name.replace(/soya beans/i, "soybeans");
  return plain.charAt(0).toUpperCase() + plain.slice(1);
}

function freedPanel(scenario, curve) {
  const element = document.getElementById("freed-chart");
  const items = scenario.cropland_freed.map((r) => ({ item: itemLabel(r.item), value: r.value / 1e6 }));
  const top = items.slice(0, 5);
  const rest = items.slice(5).reduce((s, r) => s + r.value, 0);
  const rows = [
    ...top,
    { item: "Hay land", value: curve.cropland_freed_hay / 1e6 },
    ...(rest > 0.005 ? [{ item: "Other feed", value: rest }] : []),
  ].sort((a, b) => b.value - a.value);
  if (curve.cropland_freed <= 0) {
    element.replaceChildren();
    return;
  }
  setChart("freed-chart", Plot.plot({
    width: width(element),
    height: 30 * rows.length + 60,
    marginLeft: 130,
    marginBottom: 48,
    style: plotStyle(),
    x: { label: "Cropland freed (Mha)", labelAnchor: "center", labelOffset: 38, labelArrow: "none", grid: true },
    y: { domain: rows.map((r) => r.item), label: null, tickSize: 0 },
    marks: [Plot.barX(rows, { x: "value", y: "item", fill: COLORS.context }), Plot.ruleX([0], { stroke: COLORS.hairline })],
  }));
}

async function render() {
  document.getElementById("share-value").textContent = state.share;
  const id = scenarioId();
  const scenario = await loadJson(`${DATA}/scenarios/${id}.json`);
  if (id !== scenarioId()) return;
  const curve = index.curves.find((c) => c.id === id);
  headlines(scenario, curve);
  proteinPanel(scenario);
  substitutesPanel(scenario);
  livestockPanel(scenario, curve);
  landPanel(scenario, curve);
  const base = index.kcal[`share_000_${state.mix}`];
  const kcal = index.kcal[`share_${String(state.share).padStart(3, "0")}_${state.mix}`];
  document.getElementById("kcal-note").textContent =
    `Protein stays the same; food energy changes by ${signed(kcal - base)} kcal per person and day because plant foods carry different energy per gram of protein. Figures are food supply, including waste (${index.base_years}).`;
}

function buttons(groupId, onPress) {
  const group = document.getElementById(groupId);
  group.addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    for (const other of group.querySelectorAll("button")) other.setAttribute("aria-pressed", String(other === button));
    onPress(button.dataset.value);
    render();
  });
}

// PNG export: the chart's title with the share replaced, the scenario
// settings, the legend, the chart itself and its sources.
const EXPORT_SCALE = 2;
const EXPORT_PAD = 28;
const EXPORT_FONT = "Roboto, 'Helvetica Neue', Arial, sans-serif";

function scenarioLine() {
  const mix = index.mixes.find((m) => m.id === state.mix)?.label ?? state.mix;
  const exports = state.stopExports ? "livestock exports stopped" : "livestock exports kept";
  return `${mix} · ${exports} · ${index.country_name}, ${index.base_years}`;
}

function wrapText(context, text, maxWidth) {
  const lines = [];
  let line = "";
  for (const word of text.split(" ")) {
    const test = line ? `${line} ${word}` : word;
    if (context.measureText(test).width > maxWidth && line) {
      lines.push(line);
      line = word;
    } else {
      line = test;
    }
  }
  return [...lines, line];
}

function svgImage(svg) {
  const copy = svg.cloneNode(true);
  copy.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  const box = svg.getBoundingClientRect();
  copy.setAttribute("width", box.width);
  copy.setAttribute("height", box.height);
  const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(copy)], { type: "image/svg+xml" }));
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => { URL.revokeObjectURL(url); resolve({ image, width: box.width, height: box.height }); };
    image.onerror = reject;
    image.src = url;
  });
}

function legendItems(chart) {
  if (!chart.hasAttribute("data-legend")) return [];
  return [["Today", COLORS.context], ["Scenario", COLORS.teal]];
}

function textBlock(context, text, font, color, width) {
  context.font = font;
  return { lines: wrapText(context, text, width), font, color };
}

async function exportChart(chartId) {
  const chart = document.getElementById(chartId);
  const svg = chart.querySelector("svg");
  if (!svg) return;
  const { image, width, height } = await svgImage(svg);
  const card = chart.closest(".card");
  const title = `${document.getElementById(chart.dataset.title).textContent} (${state.share} % of animal protein replaced)`;
  const sources = [...card.querySelectorAll(".sources li")].map((li) => li.textContent.trim()).join("; ");
  const canvas = document.createElement("canvas");
  const context = canvas.getContext("2d");
  const inner = width;
  const blocks = [
    textBlock(context, title, `300 22px ${EXPORT_FONT}`, COLORS.charcoal, inner),
    textBlock(context, scenarioLine(), `400 13px ${EXPORT_FONT}`, COLORS.muted, inner),
  ];
  const footer = [
    textBlock(context, `Source: ${sources}`, `400 11px ${EXPORT_FONT}`, COLORS.muted, inner),
    textBlock(context, "GIE Foundation model. Draft, not reviewed.", `400 11px ${EXPORT_FONT}`, COLORS.muted, inner),
  ];
  const lineHeight = (block) => parseInt(block.font.match(/(\d+)px/)[1], 10) * 1.4;
  const blockHeight = (list) => list.reduce((sum, b) => sum + b.lines.length * lineHeight(b), 0);
  const legend = legendItems(chart);
  const legendHeight = legend.length ? 24 : 0;
  const total = EXPORT_PAD * 2 + blockHeight(blocks) + 10 + legendHeight + height + 14 + blockHeight(footer);
  canvas.width = (width + EXPORT_PAD * 2) * EXPORT_SCALE;
  canvas.height = total * EXPORT_SCALE;
  context.scale(EXPORT_SCALE, EXPORT_SCALE);
  context.fillStyle = "#F4F4F3";
  context.fillRect(0, 0, width + EXPORT_PAD * 2, total);
  context.textBaseline = "top";
  let y = EXPORT_PAD;
  const draw = (block) => {
    context.font = block.font;
    context.fillStyle = block.color;
    for (const line of block.lines) {
      context.fillText(line, EXPORT_PAD, y);
      y += lineHeight(block);
    }
  };
  blocks.forEach(draw);
  y += 10;
  let x = EXPORT_PAD;
  context.font = `400 12px ${EXPORT_FONT}`;
  for (const [name, color] of legend) {
    context.fillStyle = color;
    context.fillRect(x, y + 1, 12, 12);
    context.fillStyle = COLORS.muted;
    context.fillText(name, x + 17, y);
    x += 17 + context.measureText(name).width + 18;
  }
  y += legendHeight;
  context.drawImage(image, EXPORT_PAD, y, width, height);
  y += height + 14;
  footer.forEach(draw);
  const link = document.createElement("a");
  const exports = state.stopExports ? "exports-stopped" : "exports-kept";
  link.download = `${chartId.replace("-chart", "")}_${index.country}_${state.share}pct_${state.mix}_${exports}.png`;
  link.href = canvas.toDataURL("image/png");
  link.click();
}

async function start() {
  index = await loadJson(`${DATA}/index.json`);
  document.getElementById("country").textContent = `the ${index.country_name}`;
  const mix = document.getElementById("mix");
  mix.replaceChildren(...index.mixes.map((m) => {
    const button = document.createElement("button");
    button.className = "button";
    button.dataset.value = m.id;
    button.textContent = m.label;
    button.setAttribute("aria-pressed", String(m.id === state.mix));
    return button;
  }));
  buttons("mix", (value) => { state.mix = value; });
  buttons("exports", (value) => { state.stopExports = value === "true"; });
  for (const button of document.querySelectorAll(".button.export")) {
    button.addEventListener("click", () => exportChart(button.dataset.chart));
  }
  const slider = document.getElementById("share");
  slider.addEventListener("input", () => { state.share = Number(slider.value); render(); });
  state.share = Number(slider.value);
  let resize;
  window.addEventListener("resize", () => { clearTimeout(resize); resize = setTimeout(render, 200); });
  render();
}

start().catch((error) => {
  document.querySelector("main").insertAdjacentHTML("afterbegin", `<p class="card">Could not load the model results: ${error.message}</p>`);
});
