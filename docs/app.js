// Web tool for the GIE Foundation plant protein model. Loads the
// precomputed grid (data/<ISO3>/index.json) and one scenario file per
// model run; draws with Observable Plot. No build step.
import * as Plot from "https://cdn.jsdelivr.net/npm/@observablehq/plot@0.6/+esm";

const DEFAULT_COUNTRY = "USA";
const DEFAULTS = { share: 5, mix: "current", stopExports: false, aquatic: true };
const RANGES = { narrow: [1, 10], wide: [1, 100] };
const COLORS = {
  teal: "#329190",
  deepTeal: "#1F6463",
  paleTeal: "#A9D3D2",
  context: "#BDBDBA",
  charcoal: "#4F4F4F",
  muted: "#6B6B69",
  hairline: "#D6D6D3",
  terracotta: "#A8533B",
  white: "#FFFFFF",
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

const state = { country: DEFAULT_COUNTRY, range: "narrow", showAnimals: false, ...DEFAULTS };
const cache = new Map();
const tables = {};
let index;
let countries = [];

const label = (group) => GROUP_LABELS[group] ?? group;
// Numbers below 1 keep two significant digits, so small policy levers do
// not round to zero.
function fmt(value, digits = 0) {
  const size = Math.abs(value);
  const shown = size > 0 && size < 1 ? Math.min(4, Math.max(digits, 1 - Math.floor(Math.log10(size)))) : digits;
  return value.toLocaleString("en-US", { maximumFractionDigits: shown, minimumFractionDigits: shown });
}
const signed = (value, digits = 0) => (value > 0 ? "+" : value < 0 ? "−" : "") + fmt(Math.abs(value), digits);
const mb = (hectares) => hectares / 1e6;
// Areas from 0.1 Mha up in Mha, smaller ones in hectares (policy levers).
const area = (hectares, digits = 1, sign = false) => {
  const text = Math.abs(hectares) >= 1e5
    ? `${(sign ? signed : fmt)(mb(hectares), digits)} Mha`
    : `${(sign ? signed : fmt)(Number(hectares.toPrecision(2)))} ha`;
  return text;
};

// Matches diet.share_key: three digits for whole percents, otherwise four
// decimals with "p" for the point (policy levers far below 1 %).
function shareKey(share) {
  return Number.isInteger(share) ? String(share).padStart(3, "0") : share.toFixed(4).replace(".", "p");
}

function scenarioId() {
  const share = shareKey(state.share);
  const aquatic = state.aquatic ? "" : "_land_only";
  return `share_${share}_${state.mix}${aquatic}${state.stopExports ? "_no_exports" : ""}`;
}

function activePreset() {
  return index.named.find((n) => n.scenario === scenarioId());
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

function setChart(id, chart, rows) {
  document.getElementById(id).replaceChildren(chart);
  tables[id] = rows;
}

function plotStyle() {
  return { fontFamily: "Roboto, 'Helvetica Neue', Arial, sans-serif", fontSize: "13px", color: COLORS.charcoal, background: "transparent" };
}

function kcalChange(curve) {
  const base = index.kcal[`share_000_${state.mix}`];
  return { base, change: index.kcal[curve.diet] - base };
}

function headlines(curve) {
  const { base, change } = kcalChange(curve);
  const items = [
    [area(curve.cropland_left_over, 1, true), "cropland freed beyond what the plant foods need"],
    [area(curve.grassland_freed, 0), "grazing land freed"],
    [`−${fmt(100 * curve.feed_fall_fraction)} %`, "livestock production (by protein)"],
    [`${signed(change)} kcal`, `food energy per person and day (today ${fmt(base)})`],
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

function comparisonTable(rows, unit) {
  const groups = [...new Set(rows.map((r) => r.group))];
  const value = (group, when) => rows.find((r) => r.group === group && r.when === when).value;
  return groups.map((group) => ({ food_group: group, today: value(group, "Today"), scenario: value(group, "Scenario"), unit }));
}

function groupedBars(id, rows, xLabel, unit, table = comparisonTable(rows, unit), marginLeft = 130) {
  const element = document.getElementById(id);
  const groups = [...new Set(rows.sort((a, b) => b.order - a.order).map((r) => r.group))];
  setChart(id, Plot.plot({
    width: width(element),
    height: 34 * groups.length + 40,
    marginLeft,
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
  }), table);
}

function proteinPanel(scenario) {
  const rows = compareRows(index.baseline, scenario.diet, (r) => r.protein, () => true);
  groupedBars("protein-chart", rows, "Protein (g per person per day)", "g protein per person per day");
  const animal = (diet) => diet.filter((r) => ANIMAL.includes(r.category)).reduce((s, r) => s + r.protein, 0);
  const total = index.baseline.reduce((s, r) => s + r.protein, 0);
  document.getElementById("protein-title").textContent =
    `Animal foods supply ${fmt((100 * animal(scenario.diet)) / total)} % of protein, against ${fmt((100 * animal(index.baseline)) / total)} % today`;
}

function substitutesPanel(scenario) {
  const rows = compareRows(index.baseline, scenario.diet, (r) => r.food_t / 1e6, (r) => r.category === "plant_protein");
  groupedBars("substitutes-chart", rows, "Food supply (million tonnes per year)", "million t per year");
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
    x: { label: "Change in domestic production (%)", labelAnchor: "center", labelOffset: 38, labelArrow: "none", domain: [Math.min(-10, ...rows.map((r) => r.change)), 0], nice: true, grid: true },
    y: { domain: rows.map((r) => r.group), label: null, tickSize: 0 },
    marks: [
      Plot.barX(rows, { x: "change", y: "group", fill: COLORS.teal }),
      Plot.ruleX([0], { stroke: COLORS.hairline }),
    ],
  }), rows.map((r) => ({ food_group: r.group, production_change_pct: r.change })));
  document.getElementById("livestock-title").textContent =
    `Livestock production falls by ${fmt(100 * curve.feed_fall_fraction)} % (by protein)`;
  document.getElementById("feed-note").textContent =
    `Feed use falls by the same share. Exports ${state.stopExports ? "stop completely" : "stay at today's level"}. Imports fall with demand.`;
}

function landLines(max) {
  const points = index.curves.filter((c) =>
    c.mix === state.mix && c.stop_exports === state.stopExports && c.include_aquatic && c.share <= max);
  const series = [
    ["cropland_freed", "Freed", COLORS.context],
    ["cropland_needed", "Needed", COLORS.paleTeal],
    ["cropland_left_over", "Left over", COLORS.teal],
  ];
  return {
    points,
    lines: series.flatMap(([key, name, color]) => points.map((p) => ({ share: p.share, value: mb(p[key]), name, color }))),
  };
}

function landPanel(scenario, curve) {
  const element = document.getElementById("land-chart");
  const max = Math.max(RANGES[state.range][1], state.share);
  const { points, lines } = landLines(max);
  const current = [
    ["Freed", COLORS.context, curve.cropland_freed],
    ["Needed", COLORS.paleTeal, curve.cropland_needed],
    ["Left over", COLORS.teal, curve.cropland_left_over],
  ].map(([name, color, value]) => ({ share: curve.share, value: mb(value), name, color }));
  const ends = lines.filter((l) => l.share === max);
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
    x: { label: "Animal protein replaced (%)", labelAnchor: "center", labelOffset: 38, labelArrow: "none", domain: [0, max] },
    y: { label: "Cropland (Mha)", labelArrow: "none", grid: true, nice: true },
    marks: [
      Plot.line(lines, { x: "share", y: "value", z: "name", stroke: "color", strokeWidth: 2 }),
      Plot.dot(current, { x: "share", y: "value", fill: "color", r: 5 }),
      Plot.text(ends.filter((e) => (e.dy ?? 0) <= 0), { x: "share", y: "value", text: "name", fill: "color", textAnchor: "start", dx: 6, dy: -7, lineAnchor: "middle" }),
      Plot.text(ends.filter((e) => (e.dy ?? 0) > 0), { x: "share", y: "value", text: "name", fill: "color", textAnchor: "start", dx: 6, dy: 7 }),
      Plot.ruleY([0], { stroke: COLORS.hairline }),
    ],
  }), points.map((p) => ({
    share_replaced_pct: p.share,
    cropland_freed_mha: mb(p.cropland_freed),
    cropland_needed_mha: mb(p.cropland_needed),
    cropland_left_over_mha: mb(p.cropland_left_over),
  })));
  document.getElementById("land-title").textContent =
    `${area(curve.cropland_freed)} of cropland freed, ${area(curve.cropland_needed)} needed for the plant foods`;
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
  const items = scenario.cropland_freed.map((r) => ({ item: itemLabel(r.item), value: mb(r.value) }));
  const top = items.slice(0, 5);
  const rest = items.slice(5).reduce((s, r) => s + r.value, 0);
  const rows = [
    ...top,
    { item: "Hay land", value: mb(curve.cropland_freed_hay) },
    ...(rest > 0.005 ? [{ item: "Other feed", value: rest }] : []),
  ].sort((a, b) => b.value - a.value);
  if (curve.cropland_freed <= 0) {
    element.replaceChildren();
    tables["freed-chart"] = [];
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
  }), [
    ...items.map((r) => ({ freed_from: r.item, cropland_freed_mha: r.value })),
    { freed_from: "Hay land", cropland_freed_mha: mb(curve.cropland_freed_hay) },
  ]);
}

const ADDITIVE_PARTNERS = 3;

function additiveRows(item) {
  const rows = index.additives.filter((r) => r.item === item);
  const tops = rows.slice(0, ADDITIVE_PARTNERS).map((r) => ({ name: r.partner_name, tonnes: r.tonnes }));
  const rest = rows.slice(ADDITIVE_PARTNERS).reduce((s, r) => s + r.tonnes, 0);
  return rest > 0 ? [...tops, { name: "Other", tonnes: rest }] : tops;
}

function additivesPanel(curve) {
  const keep = 1 - curve.monogastric_fall_fraction;
  const items = [...new Set(index.additives.map((r) => r.item))];
  const parts = items.flatMap((item, i) => additiveRows(item).map((r) => ({
    item, ...r, order: (items.length - i) * 1e9 + (r.name === "Other" ? 0 : r.tonnes),
  })));
  const rows = parts.flatMap((r) => {
    const group = `${r.item}: ${r.name}`;
    return [
      { group, when: "Today", value: r.tonnes / 1e3, order: r.order },
      { group, when: "Scenario", value: (keep * r.tonnes) / 1e3, order: r.order },
    ];
  });
  const table = parts.map((r) => ({
    additive: r.item, supplier: r.name, today_kt: r.tonnes / 1e3, scenario_kt: (keep * r.tonnes) / 1e3, unit: "thousand t per year, as traded",
  }));
  groupedBars("additives-chart", rows, "Imports (kt per year)", "kt per year", table, 175);
  const lysine = index.additives.filter((r) => r.item === "Lysine");
  const total = lysine.reduce((s, r) => s + r.tonnes, 0);
  document.getElementById("additives-title").textContent =
    `${lysine[0].partner_name} supplies ${fmt((100 * lysine[0].tonnes) / total)} % of lysine imports; feed additive imports fall by ${fmt(100 * curve.monogastric_fall_fraction, 1)} %`;
}

function animalsPanel(scenario) {
  const panel = document.getElementById("panel-animals");
  panel.hidden = !state.showAnimals;
  if (!state.showAnimals) return;
  const element = document.getElementById("animals-chart");
  const rows = scenario.animals_spared
    .map((r) => ({ ...r, total: r.domestic + r.abroad }))
    .sort((a, b) => b.total - a.total);
  const all = rows.reduce((s, r) => ({ domestic: s.domestic + r.domestic, abroad: s.abroad + r.abroad }), { domestic: 0, abroad: 0 });
  const bars = [{ animal: "All animals", ...all, total: all.domestic + all.abroad }, ...rows];
  const long = bars.flatMap((r) => [
    { animal: r.animal, where: "In the country", value: r.domestic / 1e6 },
    { animal: r.animal, where: "Abroad", value: r.abroad / 1e6 },
  ]);
  setChart("animals-chart", Plot.plot({
    width: width(element),
    height: 30 * bars.length + 50,
    marginLeft: 120,
    marginRight: 70,
    marginBottom: 48,
    style: plotStyle(),
    x: { label: "Animals spared per year (million)", labelAnchor: "center", labelOffset: 38, labelArrow: "none", grid: true, nice: true },
    y: { domain: bars.map((r) => r.animal), label: null, tickSize: 0 },
    color: { domain: ["In the country", "Abroad"], range: [COLORS.teal, COLORS.paleTeal] },
    marks: [
      Plot.barX(long, { x: "value", y: "animal", fill: "where" }),
      Plot.text(bars, { x: (r) => r.total / 1e6, y: "animal", text: (r) => fmt(r.total / 1e6, 1), textAnchor: "start", dx: 5, fill: COLORS.charcoal }),
      Plot.ruleX([0], { stroke: COLORS.hairline }),
    ],
  }), bars.map((r) => ({
    animal: r.animal,
    spared_in_country: Math.round(r.domestic),
    spared_abroad: Math.round(r.abroad),
    spared_total: Math.round(r.total),
    unit: "animals per year",
  })));
  const total = all.domestic + all.abroad;
  document.getElementById("animals-title").textContent = total >= 1e9
    ? `${fmt(total / 1e9, 1)} billion farm animals spared each year`
    : `${fmt(total / 1e6, total >= 1e7 ? 0 : 1)} million farm animals spared each year`;
}

// Controls: every button group and the slider show the state; render()
// draws the charts for it.
function setPressed(groupId, value) {
  for (const button of document.getElementById(groupId).querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.value === value));
  }
}

function syncControls() {
  const [min, max] = RANGES[state.range];
  const slider = document.getElementById("share");
  slider.min = min;
  slider.max = max;
  slider.value = state.share;
  document.getElementById("share-value").textContent = fmt(state.share);
  document.getElementById("range-min").textContent = `${min} %`;
  document.getElementById("range-max").textContent = `${max} %`;
  setPressed("range", state.range);
  setPressed("mix", state.mix);
  setPressed("exports", String(state.stopExports));
  setPressed("animals-toggle", String(state.showAnimals));
  const preset = activePreset();
  const isDefault = !preset && state.share === DEFAULTS.share && state.mix === DEFAULTS.mix
    && state.stopExports === DEFAULTS.stopExports && state.aquatic;
  setPressed("presets", preset ? preset.id : isDefault ? "default" : "");
  document.getElementById("preset-note").textContent = preset
    ? `${preset.description}. That is ${fmt(preset.share)} % of the country's animal protein supply. Source: ${preset.source}.`
    : "";
}

async function render() {
  syncControls();
  const id = scenarioId();
  const scenario = await loadJson(`data/${state.country}/scenarios/${id}.json`);
  if (id !== scenarioId()) return;
  const curve = index.curves.find((c) => c.id === id);
  headlines(curve);
  proteinPanel(scenario);
  substitutesPanel(scenario);
  livestockPanel(scenario, curve);
  landPanel(scenario, curve);
  additivesPanel(curve);
  animalsPanel(scenario);
  const { change } = kcalChange(curve);
  document.getElementById("kcal-note").textContent =
    `Protein stays the same. Food energy changes by ${signed(change)} kcal per person and day because plant foods carry different energy per gram of protein. Figures are food supply, including waste (${index.base_years}).`;
}

function buttons(groupId, onPress) {
  document.getElementById(groupId).addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    onPress(button.dataset.value);
    if (!index.curves.some((c) => c.id === scenarioId())) Object.assign(state, { share: DEFAULTS.share, aquatic: true });
    render();
  });
}

function makeButton(value, text, title) {
  const button = document.createElement("button");
  button.className = "button";
  button.type = "button";
  button.dataset.value = value;
  button.textContent = text;
  if (title) button.title = title;
  return button;
}

function applyPreset(value) {
  const preset = index.named.find((n) => n.id === value);
  const settings = preset
    ? { share: preset.share, mix: preset.mix, stopExports: preset.stop_exports, aquatic: preset.include_aquatic }
    : DEFAULTS;
  Object.assign(state, settings);
  if (state.share > RANGES.narrow[1]) state.range = "wide";
}

function countryControls() {
  document.getElementById("country").textContent = `the ${index.country_name}`;
  document.getElementById("mix").replaceChildren(...index.mixes.map((m) => makeButton(m.id, m.label)));
  const presets = [
    makeButton("default", `${DEFAULTS.share} % replaced`),
    ...index.named.map((n) => makeButton(n.id, n.name, n.description)),
  ];
  document.getElementById("presets").replaceChildren(...presets);
  document.getElementById("presets-control").hidden = index.named.length === 0;
}

async function selectCountry(iso3) {
  const next = await loadJson(`data/${iso3}/index.json`);
  index = next;
  Object.assign(state, { country: iso3, ...DEFAULTS });
  state.range = "narrow";
  if (!index.mixes.some((m) => m.id === state.mix)) state.mix = index.mixes[0].id;
  countryControls();
  drawSelection();
  document.getElementById("country-select").value = iso3;
  await render();
}

// Country picker: a Winkel Tripel map precomputed by src/grid.py. Countries
// with results are pale teal, those with policy scenarios teal.
const SVG = "http://www.w3.org/2000/svg";

function mapStatus(iso3) {
  const country = countries.find((c) => c.iso3 === iso3);
  if (!country) return { fill: COLORS.hairline, active: false };
  return { fill: country.named > 0 ? COLORS.teal : COLORS.paleTeal, active: true };
}

function svgElement(name, attributes) {
  const element = document.createElementNS(SVG, name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  return element;
}

function countryPath(shape) {
  const { fill, active } = mapStatus(shape.iso3);
  const path = svgElement("path", { d: shape.d, fill, stroke: COLORS.white, "stroke-width": 0.5, "data-iso3": shape.iso3 });
  const title = svgElement("title", {});
  title.textContent = active ? shape.name : `${shape.name}: no results yet`;
  path.append(title);
  if (active) {
    path.classList.add("active");
    path.setAttribute("tabindex", "0");
    path.setAttribute("role", "button");
    path.setAttribute("aria-label", `Show ${shape.name}`);
    path.addEventListener("click", () => selectCountry(shape.iso3));
    path.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); selectCountry(shape.iso3); }
    });
  }
  return path;
}

function drawMap(world) {
  const svg = svgElement("svg", { viewBox: `0 0 ${world.width} ${world.height}`, role: "group", "aria-label": "World map: choose a country" });
  svg.append(svgElement("path", { d: world.border, fill: COLORS.white, stroke: COLORS.muted, "stroke-width": 0.8 }));
  svg.append(...world.countries.map(countryPath));
  svg.append(svgElement("g", { class: "selection" }));
  document.getElementById("map").replaceChildren(svg);
}

function drawSelection() {
  const layer = document.querySelector("#map .selection");
  if (!layer) return;
  const outlines = [...document.querySelectorAll(`#map path[data-iso3="${state.country}"]`)].map((path) =>
    svgElement("path", { d: path.getAttribute("d"), fill: "none", stroke: COLORS.charcoal, "stroke-width": 1.6, "pointer-events": "none" }));
  layer.replaceChildren(...outlines);
}

function countrySelect() {
  const select = document.getElementById("country-select");
  select.replaceChildren(...countries.map((c) => {
    const option = document.createElement("option");
    option.value = c.iso3;
    option.textContent = c.name;
    return option;
  }));
  select.addEventListener("change", () => selectCountry(select.value));
}

// Downloads. The PNG carries the chart's title with the share replaced, the
// scenario settings, the legend, the chart itself and its sources. The CSV
// carries the numbers behind the chart, with the settings in every row.
const EXPORT_SCALE = 2;
const EXPORT_PAD = 28;
const EXPORT_FONT = "Roboto, 'Helvetica Neue', Arial, sans-serif";

function mixLabel() {
  return index.mixes.find((m) => m.id === state.mix)?.label ?? state.mix;
}

function scenarioLine() {
  const preset = activePreset();
  const exports = state.stopExports ? "livestock exports stopped" : "livestock exports kept";
  const fish = state.aquatic ? "" : " · fish not replaced";
  return `${preset ? `${preset.name} · ` : ""}${mixLabel()} · ${exports}${fish} · ${index.country_name}, ${index.base_years}`;
}

function fileName(chartId, extension) {
  const exports = state.stopExports ? "exports-stopped" : "exports-kept";
  return `${chartId.replace("-chart", "")}_${index.country}_${state.share}pct_${state.mix}_${exports}.${extension}`;
}

function download(name, href) {
  const link = document.createElement("a");
  link.download = name;
  link.href = href;
  link.click();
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
  copy.setAttribute("xmlns", SVG);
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

const LEGENDS = {
  compare: [["Today", COLORS.context], ["Scenario", COLORS.teal]],
  animals: [["In the country", COLORS.teal], ["Abroad", COLORS.paleTeal]],
};

function legendItems(chart) {
  if (!chart.hasAttribute("data-legend")) return [];
  return LEGENDS[chart.dataset.legend || "compare"];
}

function textBlock(context, text, font, color, width) {
  context.font = font;
  return { lines: wrapText(context, text, width), font, color };
}

function chartSources(chart) {
  return [...chart.closest(".card").querySelectorAll(".sources li")].map((li) => li.textContent.trim()).join("; ");
}

async function exportPng(chartId) {
  const chart = document.getElementById(chartId);
  const svg = chart.querySelector("svg");
  if (!svg) return;
  const { image, width, height } = await svgImage(svg);
  const title = `${document.getElementById(chart.dataset.title).textContent} (${state.share} % of animal protein replaced)`;
  const canvas = document.createElement("canvas");
  const context = canvas.getContext("2d");
  const blocks = [
    textBlock(context, title, `300 22px ${EXPORT_FONT}`, COLORS.charcoal, width),
    textBlock(context, scenarioLine(), `400 13px ${EXPORT_FONT}`, COLORS.muted, width),
  ];
  const footer = [
    textBlock(context, `Source: ${chartSources(chart)}`, `400 11px ${EXPORT_FONT}`, COLORS.muted, width),
    textBlock(context, "GIE Foundation model. Draft, not reviewed.", `400 11px ${EXPORT_FONT}`, COLORS.muted, width),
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
  download(fileName(chartId, "png"), canvas.toDataURL("image/png"));
}

function csvCell(value) {
  const text = typeof value === "number" ? String(Number(value.toPrecision(6))) : String(value ?? "");
  return /[",\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

function csvText(rows) {
  const columns = Object.keys(rows[0]);
  return [columns, ...rows.map((row) => columns.map((c) => row[c]))].map((r) => r.map(csvCell).join(",")).join("\n") + "\n";
}

function exportCsv(chartId) {
  const rows = tables[chartId];
  if (!rows?.length) return;
  const chart = document.getElementById(chartId);
  const settings = {
    country: index.country,
    base_years: index.base_years,
    named_scenario: activePreset()?.name ?? "",
    share_replaced_pct: state.share,
    substitute_mix: mixLabel(),
    fish_replaced: state.aquatic,
    livestock_exports: state.stopExports ? "stopped" : "kept",
  };
  const body = rows.map((row) => ({ ...settings, ...row, data_sources: chartSources(chart) }));
  const url = URL.createObjectURL(new Blob([csvText(body)], { type: "text/csv;charset=utf-8" }));
  download(fileName(chartId, "csv"), url);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function extendedToggle() {
  const toggle = document.getElementById("extended-toggle");
  const panel = document.getElementById("extended");
  toggle.addEventListener("click", () => {
    const open = toggle.getAttribute("aria-expanded") !== "true";
    toggle.setAttribute("aria-expanded", String(open));
    toggle.textContent = open ? "Hide extended options" : "Show extended options";
    panel.hidden = !open;
    toggle.closest(".controls").classList.toggle("open", open);
  });
}

async function start() {
  const [world, list] = await Promise.all([loadJson("data/world.json"), loadJson("data/countries.json")]);
  countries = list;
  drawMap(world);
  countrySelect();
  extendedToggle();
  buttons("presets", applyPreset);
  buttons("range", (value) => {
    state.range = value;
    const [min, max] = RANGES[value];
    state.share = Math.min(Math.max(state.share, min), max);
    state.aquatic = true;
  });
  buttons("mix", (value) => { state.mix = value; });
  buttons("exports", (value) => { state.stopExports = value === "true"; });
  buttons("animals-toggle", (value) => { state.showAnimals = value === "true"; });
  for (const button of document.querySelectorAll(".button.export")) {
    const save = button.dataset.format === "csv" ? exportCsv : exportPng;
    button.addEventListener("click", () => save(button.dataset.chart));
  }
  const slider = document.getElementById("share");
  slider.addEventListener("input", () => { state.share = Number(slider.value); state.aquatic = true; render(); });
  let resize;
  window.addEventListener("resize", () => { clearTimeout(resize); resize = setTimeout(render, 200); });
  const first = countries.some((c) => c.iso3 === DEFAULT_COUNTRY) ? DEFAULT_COUNTRY : countries[0].iso3;
  await selectCountry(first);
}

start().catch((error) => {
  document.querySelector("main").insertAdjacentHTML("afterbegin", `<p class="card">Could not load the model results: ${error.message}</p>`);
});
