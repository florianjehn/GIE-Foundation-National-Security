# Build spec: FSNS plant-protein resilience model

For a Claude instance building the analysis repo behind the GIE Foundation white paper *Food security is national security: increasing resilience with plant protein*. Florian Jehn leads the research; you work with him, nobody else codes on this.

Written 2026-12-11. Hard deadline: full paper draft with results by **February 2027**, so build lean and get end-to-end numbers early, then refine.

---

## 0. Read first

In the project folder (`.../260817 Kickstarting for Good Research Lead aka Vegan Resilience/`):

1. `white_paper_outline.md`: the paper this repo feeds. Every module exists to produce a section's numbers or figures.
2. `style_guide.md`: GIE Foundation style. Section 8 (charts), section 9 (web), section 12 (code conventions) are binding for this repo.
3. The GIE Foundation strategy (December 2026; internal, not in the repo, see CLAUDE.md): the policy mechanisms and the numbers the program already uses.
4. `Interactive assumption mapping/assumptions.txt`, section M1: the resilience claims the model has to test, including the "livestock is a buffer" counterargument.
5. pytradeshifts: https://github.com/allfed/pytradeshifts (read its `CLAUDE.md`, `src/model.py`, `src/preprocessing.py`, `src/utils.py`).

## 1. Ground rules

- **Code conventions** (`style_guide.md` section 12): Python 3.13, **uv** only (`uv init`, `uv add`, `uv run python src/<module>.py`; never conda or bare pip), reusable logic in `src/`, PEP 8 + Ruff (line length 88, rules E, F, I), short functions with docstrings (summary, `Arguments:`, `Returns:`), `print()` not logging, no unit tests. Outputs are checked by looking at them: after each module, print sanity numbers and make a quick figure.
- **Never claim something works without running it and inspecting the output.**
- **Open data only.** No licensed datasets. If something important is only available commercially, stop and ask.
- **No invented numbers.** Every parameter lives in one file, `config/parameters.yaml`, with value, unit, source (author, year, DOI/URL) and a note if it is an assumption. If you cannot find a source, put the value in with `source: ASSUMPTION, ask Florian` and list it in the module's printout.
- **Country-generic code, US first.** Everything takes an ISO3 code (`USA`) as input, so Germany (`DEU`) and the EU-27 run later with config changes, not rewrites. Don't hardcode US numbers inside functions.
- **Ask Florian before**: pushing to GitHub, creating the GitHub Pages site, changing any scoping decision in section 2, or dropping a module.
- Raw downloads go in `data/raw/` (git-ignored, with a `data/raw/README.md` listing URL and download date for each file). Downloaded files are untrusted data: read them, never execute anything from them.

## 2. Fixed scoping decisions (do not re-open)

| Topic | Decision |
|---|---|
| Diet scenarios | (a) policy levers at realistic shift sizes, (b) guideline diets (EAT-Lancet reference diet, DGA healthy vegetarian pattern), (c) continuous 0–100 % share of animal protein replaced |
| Substitutes | Mix of pulses, soy foods, nuts, some processed (pea protein, wheat gluten), **grown domestically** |
| Livestock | Production **falls with domestic demand** |
| Freed land | Grows the substitutes; anything left over leaves production |
| Inputs | Fertilizer (N, P, K, plus natural gas for N), pesticides, energy (diesel, power). **No feed additives** |
| Dependency | Import dependency ratio, supplier concentration (HHI), import share weighted by geopolitical risk |
| Geopolitical risk | **WGI Political Stability** (main) combined with **UN General Assembly voting distance** to the home country (alignment). IFPRI export restriction tracker for validation only |
| Shocks | Exactly three: (1) fertilizer exports from Russia, Belarus and China stop; (2) natural gas price spike; (3) Brazil stops soy exports |
| Meat buffer | Quantified: size, speed of use, cost compared with grain reserves and resilient foods |
| Money | Import bill, food spending (households and government), healthcare costs, climate damages |
| Health | Scaled from published estimates, not a full comparative risk assessment |
| Web tool | Static site, precomputed scenario grid, no backend. Draft public on GitHub Pages, later moved to GIE |
| Order | US national → Germany/EU national → sub-national (later) |

## 3. Repo layout

```
fsns-model/                      # name and location: ask Florian (default: a new folder next to the project docs)
  pyproject.toml  uv.lock  README.md  LICENSE (Apache 2.0, matches pytradeshifts)
  .gitignore                     # data/raw/, results/cache/, .venv/
  config/
    parameters.yaml              # every number with unit + source
    scenarios.yaml               # diet scenarios, presets, grid ranges
    countries.yaml               # per-country settings (ISO3, base years, alignment reference)
    hs_codes.yaml                # HS codes for inputs
  data/
    raw/                         # downloads, git-ignored
    processed/                   # tidy CSVs written by the modules
  src/
    download.py                  # fetch all raw data, idempotent
    trade_network.py             # vendored + adapted pieces of pytradeshifts
    baseline.py
    diet.py
    production.py
    inputs.py
    trade.py
    dependency.py
    shocks.py
    buffer.py
    impacts.py
    grid.py
    figures.py
    plot_style.py                # GIE chart style (tokens from style_guide.md)
    run_all.py                   # runs the pipeline for one country
  results/
    tables/  figures/  grid/     # grid/ = JSON for the web tool
  site/                          # the web tool (static)
```

Each module has a `main()` that reads from `data/processed/` and `config/`, writes tidy CSVs (long format: `country, scenario, item, variable, unit, value`) to `data/processed/`, and prints a short summary. `run_all.py` calls them in order.

## 4. Data sources

Check current URLs and terms when downloading; the list below is a starting point.

| Data | Source | Used in |
|---|---|---|
| Food balances (supply, production, imports, exports, feed, food, protein g/cap/day, kcal) | FAOSTAT domain **FBS** (bulk download) | baseline, diet |
| Crop and livestock production, yields, area | FAOSTAT **QCL**; USDA NASS Quick Stats | baseline, production |
| Bilateral food trade | FAOSTAT **TM** (detailed trade matrix) | trade |
| Fertilizer use by nutrient | FAOSTAT **RFN**; USDA ERS "Fertilizer Use and Price" (per crop application rates) | inputs |
| Pesticide use | FAOSTAT **RP**; USDA NASS Agricultural Chemical Use Program; USDA ERS/ARMS | inputs |
| On-farm energy | USDA ERS / ARMS cost and returns; EIA; LCA literature for livestock operations and cold chain | inputs |
| Input domestic production | USGS Mineral Commodity Summaries (nitrogen, phosphate rock, potash); EIA (gas, diesel) | inputs, dependency |
| Bilateral input trade | CEPII **BACI** (HS92 or HS17, free) | trade, dependency |
| Feed use by species | USDA ERS Feed Grains Database (grain-consuming animal units) | production |
| Governance risk | World Bank **Worldwide Governance Indicators**, Political Stability and Absence of Violence/Terrorism | dependency |
| Alignment | Voeten / Bailey, Strezhnev & Voeten (2017) UN General Assembly voting data and ideal points (Harvard Dataverse) | dependency |
| Export restrictions | IFPRI Food and Fertilizer Export Restrictions Tracker | dependency (validation), shocks |
| Emissions per kg | Poore & Nemecek (2018), Science, data supplement | impacts |
| Social cost of GHG | US EPA (2023) SC-GHG report | impacts |
| Prices | USDA ERS (food prices, USDA Foods), BLS average prices, BACI/FAOSTAT unit values | impacts |
| Health | Springmann et al. (2016) PNAS; Springmann et al. (2018) Lancet Planetary Health; GBD dietary risks as a check | impacts |
| Guideline diets | Willett et al. (2019) EAT-Lancet; Dietary Guidelines for Americans 2020–2025 (healthy vegetarian pattern) | diet |
| Fertilizer shock yield response | Ahvo et al. (2023), Nature Food, input shock yield effects | shocks |
| Policy lever sizes | GIE strategy PDF now; Michael Taylor's policy map (January 2027) later | diet |

**Base year**: the latest year with FBS, QCL and TM all complete; average three years around it (e.g. 2021–2023) to smooth out noise. Put the years in `countries.yaml`.

## 5. Modules

### 5.1 `download.py`
Fetches every raw file into `data/raw/`, skips files that already exist, and writes the README with URLs and dates. FAOSTAT bulk ZIPs are large; download once.

### 5.2 `trade_network.py` (reuse of pytradeshifts)
Do **not** add pytradeshifts as a dependency: it pins numpy 1.26 and Python 3.12. Copy the functions we need and adapt them to current pandas/numpy, keeping the Apache 2.0 notice and a header comment that says where each function came from (file and function name in pytradeshifts). We need:
- `read_faostat_bulk`, `_prep_trade_matrix`, `_prep_production_vector`, `_unify_indices`, `rename_countries` (preprocessing.py)
- `prebalance`, `correct_reexports` (model.py): the Croft et al. (2018) re-export correction, so imports are attributed to the producing country, not a transit hub
- `apply_scenario` logic (model.py) for the Brazil shock
- `get_stability_index` pattern (utils.py) for reading the WGI file

Check the adapted re-export correction against pytradeshifts' own output for one crop and year (e.g. soybeans) by running the original in its own uv environment in the scratchpad. Print the difference.

### 5.3 `baseline.py`
For the country and base years, per FBS item: production, imports, exports, stock change, food, feed, seed, losses, processing, other uses; kcal and protein per capita per day. Group items into: animal products (bovine, pig, poultry, sheep/goat, other meat, offals, eggs, milk and dairy, animal fats), aquatic products (kept separate), plant protein foods (pulses, soy, nuts, …) and the rest.

Sanity printout: total and animal protein per capita per day, share of animal protein, feed share of maize and soybean use. Compare with published USDA/FAO figures and print both.

### 5.4 `diet.py`
Turns a scenario into new per-capita demand per FBS item.

- **Share scenario** (`s` from 0 to 1): remove share `s` of the protein from land animal products (aquatic products optional via a config flag, default off), and add the same protein from the substitute mix. Replace **on a protein basis**; report the kcal change. Each substitute is defined in raw-crop equivalents (e.g. tofu → soybeans, pea protein → dry peas) with conversion factors and protein content in `parameters.yaml`.
- **Substitute mix presets** (in `scenarios.yaml`): `pulse_heavy`, `balanced` (default), `soy_heavy`. Shares by protein.
- **Guideline diets**: map the EAT-Lancet and DGA healthy vegetarian food groups onto FBS items; scale to current total kcal; derive the implied replacement.
- **Policy levers**: each lever = meals affected per year × animal protein per meal × shift share. Convert to a national-equivalent `s` and to item-level changes. Start with the strategy numbers (e.g. a 5 % shift of the meat in federal programs); keep every lever's inputs in `scenarios.yaml` so the policy map can replace them later.

Output: demand per item for each scenario.

### 5.5 `production.py`
- **Animal products**: the change in domestic demand reduces domestic production and imports **in proportion to their current share of domestic supply**. Exports stay at baseline. (This is our reading of "production falls with demand"; state it in the README and flag it to Florian at the first check-in.)
- **Feed**: allocate FBS feed use per crop to species using the ERS grain-consuming animal units; reduce feed per species in proportion to the reduction in that species' production. Include oilseed meals (soybean cake) and DDGS where data allows.
- **Freed land** = reduced feed tonnes / domestic yield, per crop.
- **Substitutes**: extra crop demand / domestic yield = land needed. If freed land ≥ land needed, the rest leaves production. If not, report the gap and assume the gap is imported (flag it; it should not happen for realistic shares).
- Output: production, imports, area per crop and product per scenario.

### 5.6 `inputs.py`
Per crop: N, P₂O₅, K₂O, pesticide active ingredient and energy per hectare (ERS/ARMS rates; literature for pulses, with the N-fixation effect of legumes). Per livestock product: direct energy (housing, manure handling, processing, cold chain) from LCA literature. Multiply by the areas and tonnes from `production.py`.

Natural gas: N fertilizer × gas intensity of ammonia (GJ per t N; source it, e.g. IEA or IFA). Split each input into domestic production and imports using USGS/EIA plus BACI.

HS codes in `hs_codes.yaml`: 2814 (ammonia), 3102 (N fertilizers), 3103 (P), 3104 (K), 3105 (mixed), 2510 (phosphate rock), 3808 (pesticides), 2711 (natural gas), 2710 (petroleum oils incl. diesel). Check and adjust.

Sanity printout: total N, P, K use vs FAOSTAT RFN; share of N going to feed crops.

### 5.7 `trade.py`
- Food: re-export corrected bilateral matrix (from `trade_network.py`) → current import shares by partner per item. Scenario import changes are spread over partners **pro rata to current shares**.
- Inputs: the same with BACI, for the import part of each input.
- Output: imports by item × partner × scenario, in tonnes and in USD (unit values).

### 5.8 `dependency.py`
Per item and input, per scenario:
- **Import dependency ratio**: IDR = imports / domestic use
- **Supplier concentration**: HHI = Σᵢ sᵢ², where sᵢ = partner i's share of imports (0–1)
- **Partner risk** rᵢ ∈ [0, 1]:
  - governance: r_gov,i = (2.5 − PVᵢ) / 5, with PV the WGI Political Stability estimate (range about −2.5 to 2.5; **check the current WGI scale**, it was revised recently, and adapt the normalization)
  - alignment: r_align,i = |IPᵢ − IP_home| / max_j |IP_j − IP_home|, with IP the UN voting ideal point for the latest available year; home = USA (later DEU / EU median)
  - combined: rᵢ = 0.5 · r_gov,i + 0.5 · r_align,i (weights in `parameters.yaml`; also output each component alone as a variant)
- **Risk-weighted import share**: RWIS = IDR × Σᵢ sᵢ rᵢ
- **Risk-weighted concentration** (EU critical raw materials style): HHI_r = Σᵢ sᵢ² rᵢ. Before using the EU formula as the citation, read the EU 2023 CRM methodology document and match it exactly, or describe ours as "adapted from".
- **Headline**: imports from high-risk partners, i.e. the tonnes and USD from partners with rᵢ in the top third (threshold in config), aggregated over food (by protein and kcal) and over inputs (by nutrient and by value).
- **Validation**: list the partners that appear in the IFPRI tracker with fertilizer or food export restrictions since 2022, and print their rᵢ. They should mostly be high. If not, tell Florian.

### 5.9 `shocks.py`
Run each shock for the baseline diet and for every scenario in the grid. Report **calories, protein and cost at risk** (absolute and per capita).

1. **Fertilizer cutoff (Russia, Belarus, China)**: remove their share of N, P, K imports (BACI). Replacement from other suppliers within one season is a parameter (0 %, 50 %; default 0 % for the short run). The nutrient shortfall is distributed over crops in proportion to use, and yield losses follow Ahvo et al. (2023) style responses (or simpler per-crop elasticities if those can't be reproduced; flag it). Calories lost: food crops directly; feed crops through feed-to-food conversion. The plant-protein scenarios use less fertilizer and fewer feed calories, so the same cutoff should hit them less. Show that rather than assume it.
2. **Natural gas price spike**: price multipliers (×2, ×3, ×5 of the base-year price; the 2021–2022 European spike is the reference). Pass through to N fertilizer cost (gas share of ammonia cost from the literature) and to on-farm and processing energy. Output: change in production cost per kg protein and in total national food production cost, baseline vs scenario. No yield effect in version 1 (say so).
3. **Brazil stops soy exports**: set Brazil's soybean (and soybean cake/oil) exports to zero in the trade network and let the network redistribute. For the US, the effect comes mostly **through prices**, since the US is a net soy exporter. Use a world price elasticity from the literature (parameter) to estimate the soy price rise, and pass it through to feed costs → the cost of animal protein. Also report how much extra US soy the rest of the world would pull in. For Germany/EU this shock is direct, since the EU imports a lot of soy. Build it generic, so the same code gives a physical shortfall where imports are large.

### 5.10 `buffer.py`
The "livestock is a buffer" counterargument:
- **Size**: human-edible calories and protein in current feed use (maize, soybeans, wheat, sorghum, barley); also the calories in the standing herd.
- **Speed**: month by month after a shock, how much of that can reach people. Limits: slaughter and processing capacity (USDA NASS weekly slaughter), cold storage capacity, time to redirect grain to food processing. Parameters with sources; a simple monthly model over 12 months is enough.
- **Cost**: the cost of keeping that buffer through the livestock system, compared with storing the same calories as grain (storage cost per t per year) and with resilient foods (literature, e.g. ALLFED work on resilient foods; ask Florian for his preferred sources).
- Output: one table and one figure: usable calories over time, and cost per stored calorie by option.

### 5.11 `impacts.py`
Per scenario, relative to baseline:
- **Emissions**: Δ production × Poore & Nemecek (2018) per kg factors (use US-specific values where the dataset allows, global medians otherwise). Land use change on/off flag. Sensitivity: carbon opportunity cost of land leaving production (Hayek et al. 2021, Nature Sustainability).
- **Import bill**: Δ imports × unit values, for food and inputs.
- **Food spending**: Δ quantities × retail prices (ERS, BLS), for households, plus government procurement for the policy levers (USDA Foods prices). Compare with the strategy's $450 million figure for the 5 % lever and explain any difference.
- **Healthcare costs**: scaled from published estimates; label as illustrative.
- **Climate damages**: Δ CO₂e × social cost of GHG (EPA 2023; the value and discount rate are parameters; also report at a lower value as sensitivity).
- **Health**: deaths avoided and life-years per year, scaled from Springmann et al. by the change in red meat, processed meat, legumes, nuts, fruit and vegetable intake. Label as an estimate from the literature, not our own model.

### 5.12 `grid.py`
Precompute everything for the web tool:
- share `s` from 0 to 1 in steps of 0.05 × 3 substitute presets
- plus guideline diet presets and policy lever presets
- for each: headline metrics, item-level food composition, imports by partner (top 10 + other), inputs, dependency scores, shock results, impacts
- write one compact JSON per scenario plus an index file to `results/grid/`. Keep the total under ~20 MB. Round values sensibly.

### 5.13 `figures.py` and `plot_style.py`
`plot_style.py` sets the GIE chart style from `style_guide.md` section 8:
- colors: stone `#F4F4F3` background (white for print), categorical order teal `#329190`, terracotta `#A8533B`, charcoal `#4F4F4F`, pale teal `#A9D3D2`, travertine `#C9B99A`; context grey `#BDBDBA`
- Roboto font
- no box, no ticks, no vertical gridlines; direct labels
- left-aligned charcoal titles that state the finding
- export PNG at 300 dpi and SVG

`figures.py` makes one function per paper figure (see the outline; roughly 2–3 per section II–V). Look at each figure after making it.

## 6. Web tool (`site/`)

- Plain HTML, CSS and JavaScript; one small chart library loaded from a CDN (e.g. Observable Plot) is fine. No build step and no framework, so it runs from GitHub Pages as-is.
- Loads `results/grid/index.json` and fetches scenario JSONs on demand (copy the grid into `site/data/` at build time).
- Controls: slider for the share replaced, substitute preset selector, preset buttons for the guideline diets and policy levers.
- Panels, in paper order: food composition, imports by partner country (bar chart; a map is optional, later), inputs, dependency, the three shocks, money, emissions, health. Each panel links to its paper section and lists its sources.
- GIE web tokens and rules from `style_guide.md` section 9 (stone background, Roboto, teal and deep teal, no rounded corners, no shadows, spaced-caps labels). Must work at phone width.
- A visible "Draft, not reviewed" label until Florian says otherwise.
- Publishing: GitHub Pages from the repo (Actions or `docs/`). **Ask Florian before creating the GitHub repo or turning on Pages.**

## 7. Order of work and check-ins

Show Florian results at each check-in before going on.

| Step | Target date | Done when | Check-in |
|---|---|---|---|
| 1. Repo skeleton, `download.py`, `trade_network.py` (re-export check passes), `baseline.py` | before Christmas | US baseline printout matches FAO/USDA | ✔ baseline numbers + item grouping |
| 2. `diet.py`, `production.py` for share scenarios | end of December | 0–100 % curves for land and feed | ✔ livestock and feed assumptions |
| 3. `inputs.py`, `trade.py`, `dependency.py` | ~10 January | risk-weighted dependency for baseline and scenarios | ✔ risk index results + IFPRI check |
| 4. `impacts.py`, first figures for sections II–IV | ~17 January | all headline numbers for the share scenarios | ✔ headline numbers |
| 5. `shocks.py`, `buffer.py` | ~24 January | three shocks + buffer table | ✔ shock results |
| 6. Guideline and policy presets, `grid.py`, `site/` draft | ~31 January | web tool runs locally | ✔ web tool |
| 7. Polish figures, write methods notes for the annex | February | | |

If time runs short: drop the gas-spike pass-through to energy (keep fertilizer), simplify `buffer.py` to size + literature on speed, and skip the alignment variant outputs (keep the combined index).

## 8. Things to avoid

- Don't add a full economic equilibrium model. Prices only enter through the parameterized elasticities in `shocks.py`.
- Don't model sub-national units yet.
- Feed additives: lysine and methionine (and vitamins with good feed-share data) are in scope since 2026-12-18; see CLAUDE.md section 3. No veterinary drugs.
- Don't use the Caldara & Iacoviello GPR index in the weighting. It is only a candidate for a context figure in section I.
- Don't hide assumptions in code. If it's a number, it goes in `parameters.yaml`.

## 9. Open points to raise with Florian early

1. Repo name and location; GitHub account or organization for the draft site.
2. Whether aquatic products count as "animal protein" in the share scenarios (default: no).
3. The proportional "production and imports fall with demand" reading (section 5.5).
4. Preferred sources for resilient food costs.
5. For the Brazil soy shock, the US effect is mostly via prices. Is that framing fine for the paper, or should the shock be framed globally?
