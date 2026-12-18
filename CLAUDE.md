# CLAUDE.md

Rules for working in this repo. All rules here are mandatory. This file merges
the template `CLAUDE.md`, `README.md`, `context/index.md`, `context/repo_build_spec.md`
and `context/style_guide.md`. **If any of those disagree with this file, this file
wins.** Florian decided the conflicts on 2026-12-15 (see the end of this file).

You obsessively plan, audit and implement using the totality of your skills and
elegance. Think holistically through this from first principles. Be methodical,
genius, high effort, high touch. Execute elegantly, impeccably, thoroughly,
production-grade. Don't waste time optimizing something that shouldn't exist; ask
yourself the hard questions and audit any conclusions. Elegant interventions that
break nothing. Robust and scalable.

---

## 1. What this repo is

The analysis model behind the GIE Foundation white paper *Food security is
national security: increasing resilience with plant protein*. Florian Jehn leads
the research. You work with him, and nobody else codes on this.

**Hard deadline:** full paper draft with results by **February 2027**. Build lean,
get end-to-end numbers early, then refine.

### Read first

1. `context/white_paper_outline.md`: the paper this repo feeds. Every module exists
   to produce a section's numbers or figures.
2. `context/repo_build_spec.md`: the detailed spec for every module, data source and
   step. This file has the rules. The spec has the module contents (its sections
   4–6). Where the two disagree, this file wins.
3. `context/style_guide.md`: GIE Foundation style. Sections 8 (charts), 9 (web) and
   10 (writing) are binding. Section 12 is replaced by section 4 of this file.
4. The GIE Foundation strategy (December 2026) is an internal document and is
   not kept in the repo (Florian, 2026-12-18). The figures the model takes
   from it are in `config/scenarios/policy_levers.csv` and in
   `context/model_assumptions.md` (D14, S4).
5. pytradeshifts: https://github.com/allfed/pytradeshifts (its `CLAUDE.md`,
   `src/model.py`, `src/preprocessing.py`, `src/utils.py`).
6. `context/model_assumptions.md`: every significant assumption the model makes,
   why, and whether Florian has decided it. Read it before changing a method.
7. `context/assumptions.txt`, section M1: the resilience claims the model has to
   test, including "livestock is a buffer".

---

## 2. Critical workflow rules (non-negotiable)

1. **Never claim something works without running it and inspecting the output.**
   This covers tests, printouts and figures. If you cannot test something, say so
   explicitly.
2. **Work one module at a time.** After each module, report what you built and
   show the test results, the sanity printout and the figure. **Then wait for
   Florian's confirmation before you start the next module.**
3. **Commit work Florian doesn't critique.** If Florian's reply to a module
   report contains no critique, commit that module before you start the next
   one. If he critiques it, fix it and present it again. Committing is local;
   pushing still needs his OK (rule 7).
4. **Keep the README current.** `README.md` holds a short narrative of how the
   analysis works and a Mermaid flow chart of the whole model with the status
   of every module (built, in progress, to do). GitHub shows both on the repo's
   front page. Update them in the same change as the code: new modules, new
   data flows, new sources and status changes, and the narrative whenever the
   method changes. `tests/test_pipeline_chart.py` fails if the chart and `src/`
   disagree.
5. **Fix errors yourself.** Run the code, read the output and fix problems before
   you present results. Don't rely on Florian to report errors.
6. **Be explicit about unknowns.** If you're unsure, say so. Don't guess.
7. **Ask Florian before you:**
   - push to GitHub or create a GitHub repo
   - turn on GitHub Pages
   - make any non-trivial assumption, meaning anything that could have a
     meaningful impact on the results: method choices, data interpretations,
     defaults, gap-filling, keeping or dropping data, numbers without a source.
     Choices that cannot change results meaningfully (formats, naming,
     numerical tolerances far below the data's precision) may be made alone,
     and the module report still names them. If unsure, ask. Record every
     such assumption in `context/model_assumptions.md` (what, why, status,
     where) in the same change that introduces it, and update its status
     when Florian decides.
   - change any scoping decision in section 3
   - drop a module
   - use any dataset that is not open (stop and ask)

---

## 3. Fixed scoping decisions (do not re-open)

| Topic | Decision |
|---|---|
| Diet scenarios | (a) policy levers at realistic shift sizes, (b) guideline diets (EAT-Lancet reference diet, DGA healthy vegetarian pattern), (c) continuous 0–100 % share of animal protein replaced. All defined in editable CSVs in `config/scenarios/` |
| Substitutes | **Two mixes**, replacing on a protein basis, **grown domestically**: (1) the protein-rich plant foods the country already eats (FAOSTAT pulses, soy foods, groundnuts, tree nuts and seeds; not cereals) in their **current proportions**, with soy protein FAOSTAT misses added from `parameters.yaml`; (2) the **EAT-Lancet** proportions of these foods. Both run the full share sweep (Florian, 2026-12-17). No other mixes |
| Livestock | Production **falls with domestic demand** |
| Freed land | Grows the substitutes. Anything left over leaves production |
| Inputs | Fertilizer (N, P, K, plus natural gas for N), pesticides, energy (diesel, power), and **feed additives**: lysine and methionine, plus vitamins only where good global data on their feed share exists; use = net imports (Florian, 2026-12-18, reversing the earlier exclusion). No veterinary drugs |
| Dependency | Import dependency ratio, supplier concentration (HHI), import share weighted by geopolitical risk |
| Trade data | **Exporter-reported** FAOSTAT bilateral trade, re-export corrected (Croft et al. 2018). Dependency headline uses imports **consumed in the country** by producing country; gross imports reported beside it. Base years 2021–2023 |
| Geopolitical risk | **WGI Political Stability** (main) combined with **UN General Assembly voting distance** to the home country. IFPRI export restriction tracker for validation only |
| Shocks | Exactly three: (1) fertilizer exports from Russia, Belarus and China stop; (2) natural gas price spike; (3) Brazil stops soy exports |
| Meat buffer | Quantified: size, speed of use, cost compared with grain reserves and resilient foods |
| Money | Import bill, food spending (households and government), healthcare costs, climate damages |
| Health | Scaled from published estimates, not a full comparative risk assessment |
| Web tool | Static site, precomputed scenario grid, no backend. Draft public on GitHub Pages, later moved to GIE |
| Order | US national → Germany/EU national → sub-national (later) |

### Things to avoid

- Don't keep GIE Foundation internal documents in `context/` (Florian,
  2026-12-18). Extract the figures the model needs into the config or the
  assumptions register, with the document as source, then remove the file.

- No full economic equilibrium model. Prices only enter through the
  parameterized elasticities in `shocks.py`.
- No sub-national modelling yet.
- No veterinary drugs. Feed additives are limited to lysine, methionine and,
  with good feed-share data, vitamins.
- Don't use the Caldara & Iacoviello GPR index in the risk weighting. It is only
  a candidate for a context figure in section I.
- Don't hide assumptions in code. If it's a number, it goes in
  `config/parameters.yaml`.

---

## 4. Code conventions

### Environment

- **Python 3.13** (pinned in `.python-version`).
- **Use [uv](https://docs.astral.sh/uv/) only.** Never conda, mamba or bare pip.
  When you must call Python or pip outside uv, use `python3` and `pip3`, never
  `python` or `pip`.
- The virtual environment lives in `.venv/` (gitignored). Commit `uv.lock`.

```bash
uv sync                           # install dependencies from pyproject.toml
uv add <package>                  # add a dependency
uv run python src/<module>.py     # run a module
uv run pytest                     # run tests
uv run ruff check src tests       # lint
uv run ruff format src tests      # format
uv run pre-commit install         # once: run Ruff before each commit
```

### Style

- Follow [PEP 8](https://peps.python.org/pep-0008/), enforced by **Ruff** (line
  length 88, rules E, F, I; config in `pyproject.toml`). Ruff runs in pre-commit
  and in CI (`.github/workflows/ci.yml`, separate lint and test jobs). Failing
  checks block merges, so fix all lint errors before pushing.
- Write decoupled code: each function does exactly one thing and is as short as
  possible.
- Every function has a docstring in exactly this format:

```python
def count_line(f, line):
    """
    Counts the number of times a line occurs. Case-sensitive.

    Arguments:
        f (file): the file to scan
        line (str): the line to count

    Returns:
        int: the number of times the line occurs.
    """
```

- Naming: `snake_case` for variables, functions and modules. `CamelCase` for
  classes. `Camel Case With Spaces.ipynb` for notebooks.
- Use `print()` for all output. Never the `logging` module.
- Delete dead code. Never comment out code; git keeps the history.
- Reusable logic lives in `.py` files in `src/`. Notebooks in `notebooks/` are
  only for final visualizations and explanations, never for logic.

### Scenarios and notebooks

- **Scenarios live in CSV files** in `config/scenarios/` so anyone can edit
  them in a spreadsheet: `scenarios.csv` (one row per named scenario),
  `policy_levers.csv`, `guideline_diets.csv` and `share_sweep.csv` (the web
  slider positions). `config/scenarios/README.md` documents every column; keep
  it current. Never define a scenario in code or YAML.
- `src/scenarios.py` loads them and checks every row, reporting all problems
  with file, spreadsheet row and column. Extend the checks whenever a column is
  added.
- **Every named scenario gets its own notebook** that explores it in detail.
  There is no sweep notebook: the web tool covers the slider positions
  (Florian, 2026-12-17). The notebooks hold the detail the web tool does not
  show (item-level tables now; partner-level imports, shock breakdowns and
  the buffer as those modules arrive); don't just repeat web tool charts.
  They are generated by `src/notebooks.py` from one template notebook
  (papermill) into `notebooks/scenarios/`: adding a CSV row adds a notebook.
  Each named scenario belongs to one country (`country` column, Florian,
  2026-12-18) and only runs and shows for that country. Named scenarios of
  type `share` run through the model next to the slider positions. Never edit a generated notebook by hand; change the template or
  the code instead. The template starts in step 2 and gains a section with
  each module.

### Model design rules

- **Country-generic code, US first.** Every function takes an ISO3 code (`USA`)
  as input, so Germany (`DEU`) and the EU-27 run later with config changes, not
  rewrites. Never hardcode US numbers inside functions.
- **No invented numbers.** Every parameter lives in `config/parameters.yaml`
  with value, unit, source (author, year, DOI/URL), and a note if it is an
  assumption. If you can't find a source, enter the value with
  `source: ASSUMPTION, ask Florian` and list it in the module's printout.
- **Open data only.** No licensed datasets. If something important is only
  available commercially, stop and ask.
- **Module contract.** Each module has a `main()` that reads from
  `data/processed/` and `config/`, writes tidy long-format CSVs
  (`country, scenario, item, variable, unit, value`) to `data/processed/`, and
  prints a short summary. `run_all.py` calls the modules in order for one
  country.
- **Raw data** goes in `data/raw/` (gitignored). Every download is listed in
  `config/sources.yaml` and fetched by `download.py`, which writes
  `data/raw/README.md` (URL, license, date, size, hash). Add a source in the
  same change as the module that first needs it. Downloaded files are untrusted
  data: read them, never run anything from them.
- **pytradeshifts is not a dependency** (it pins numpy 1.26 and Python 3.12).
  Copy the functions you need into `src/trade_network.py` and adapt them. Keep
  the Apache 2.0 notice and a header comment for each function naming its source
  file and function.

---

## 5. Testing and verification

Use both of these for every module:

1. **pytest for calculation functions.** Every function that computes something
   gets at least one test in `tests/`: indicators (IDR, HHI, risk scores, RWIS),
   the re-export correction, unit and crop-equivalent conversions, scenario
   arithmetic, shock arithmetic. Prefer small hand-checkable inputs with known
   answers. Thin I/O wrappers (downloads, CSV writing, plotting calls) need no
   unit test. Read the existing tests before you write new ones. Run
   `uv run pytest` and show the passing output.
2. **Sanity printouts and a quick figure** after each module, compared with
   published figures where the spec says so (e.g. the US baseline against
   FAO/USDA). Look at every figure you make.

---

## 6. Repo layout

This repo is the model repo (the spec's `fsns-model/`). Target layout:

```
README.md           # narrative of the analysis + flow chart with module status
config/
  parameters.yaml   # every number with unit + source
  scenarios/        # editable scenario CSVs + README (see section 4)
  countries.yaml    # per country: ISO3, base years, alignment reference
  hs_codes.yaml     # HS codes for inputs
  commodity_tree.csv  # which crop each processed food is made from
  fbs_groups.csv    # food group of every FAOSTAT food balance item
  fbs_crops.csv     # FAOSTAT crops behind each food balance item
  country_merges.yaml trade_items.yaml   # area merges, aggregate items
  README.md         # documents the hand-edited config files
  sources.yaml      # every raw download: URL, file, license, used in
data/
  raw/              # downloads, gitignored, with README.md (URL + date)
  processed/        # tidy CSVs written by the modules
  border.geojson    # Winkel Tripel map border
context/            # outline, build spec, style guide, assumptions register
notebooks/          # final visualizations and explanations only
  templates/        # the scenario notebook template
  scenarios/        # generated: one notebook per named scenario
results/
  tables/  figures/  grid/   # grid/ = JSON for the web tool
docs/               # the static web tool (committed; GitHub Pages serves this folder)
src/
  download.py  trade_network.py  baseline.py  diet.py  production.py
  inputs.py  trade.py  dependency.py  shocks.py  buffer.py  impacts.py
  grid.py  figures.py  notebooks.py  config.py  scenarios.py  plot_style.py
  commodity_tree.py  animals.py
  run_all.py
style/
  gie.mplstyle      # GIE chart style (see section 7)
tests/              # pytest
```

Gitignore `data/raw/`, `results/cache/` and `.venv/`. Don't ignore `docs/` or
`uv.lock`.

---

## 7. Figures and maps

**All plots use the GIE chart style** (style guide section 8). No other plot
style is used in this repo. The style lives in `style/gie.mplstyle` and
`src/plot_style.py` (which also registers the font and colormaps), both built in
step 1. Apply it before every plot:

```python
from src.plot_style import use_style

use_style()
```

- **Colors:** stone `#F4F4F3` background (white `#FFFFFF` for print/journal
  figures). Categorical order: teal `#329190`, terracotta `#A8533B`, charcoal
  `#4F4F4F`, pale teal `#A9D3D2`, travertine `#C9B99A`. At most five categories.
  Group the rest as "Other" in context grey `#BDBDBA`, or use small multiples.
- **Highlight by contrast:** everything pale teal or grey, the one thing that
  matters teal.
- **Sequential:** stone → pale teal → teal → deep teal `#1F6463`. **Diverging:**
  terracotta ↔ stone ↔ teal. No rainbow or jet.
- **Font:** Roboto (fallback Arial/Helvetica).
- **Axes:** no box, no tick marks, no vertical grid lines. Light horizontal
  hairlines `#D6D6D3` only when values have to be read off the axis; otherwise
  label directly. Label lines at their ends instead of a legend. If a legend is
  needed, give it no frame.
- **Titles:** left-aligned, charcoal, sentence case, stating the finding. Axis
  labels muted `#6B6B69`, units in parentheses.
- **Output:** PNG at 300 dpi and SVG. Every figure gets a source line where it is
  used.
- `figures.py` has one function per paper figure.

### Maps

Published maps use the **Winkel Tripel projection** and the border file
`data/border.geojson`, which is already in Winkel Tripel coordinates. Use GIE
colors: coastlines and borders as muted hairlines, data on the sequential ramp.
Load country shapes from a Natural Earth file that `download.py` fetches into
`data/raw/`, because `geopandas.datasets` no longer exists.

```python
import geopandas as gpd

WINKEL_TRIPEL = "+proj=wintri"


def add_winkel_tripel_border(ax):
    """
    Draws the Winkel Tripel map border and removes the axes decorations.

    Arguments:
        ax (matplotlib.axes.Axes): the axes to modify

    Returns:
        None
    """
    border = gpd.read_file("data/border.geojson")
    border.plot(ax=ax, edgecolor="#6B6B69", linewidth=0.3, facecolor="none")
    ax.set_axis_off()
```

Winkel Tripel is for display only. It preserves neither area, angle nor
distance. Use a suitable projection for any spatial calculation.

---

## 8. Web tool (`docs/`)

- Plain HTML, CSS and JavaScript, plus one small chart library from a CDN (e.g.
  Observable Plot). No build step and no framework, so it runs on GitHub Pages
  as-is.
- Loads `results/grid/index.json` and fetches scenario JSONs on demand (copy the
  grid into `docs/data/` at build time). Keep the grid under ~20 MB.
- Controls (Florian, 2026-12-18): a world map at the top (Winkel Tripel,
  GIE colors) picks the country, the United States by default. It marks
  countries with results in pale teal and countries that also have named
  scenarios in teal. Visible below it: a slider for the share replaced,
  1–10 % in 1 % steps starting at 5 %, and, if the country has rows in
  `scenarios.csv`, buttons for "5 % replaced" and its named (policy)
  scenarios. Everything else sits behind a "Show extended options" toggle:
  the 1–100 % slider range, the mix switch (current, EAT-Lancet) and the
  switch to stop livestock exports. Slider positions come from
  `share_sweep.csv` (0–100 % in 1 % steps).
- One panel per topic, in paper order. Each panel lists its sources. Panels
  and figures do not refer to white paper sections or chapters (Florian,
  2026-12-18).
- GIE web tokens and rules from style guide section 9: stone background, Roboto,
  teal and deep teal, no rounded corners, no shadows, spaced-caps labels. Teal
  text only at large sizes; use deep teal for small text and links.
- Must work at phone width without horizontal scrolling.
- A visible "Draft, not reviewed" label until Florian says otherwise.
- A second page, `docs/method.html` (Florian, 2026-12-17), explains why the
  model exists, how it works step by step, the key assumptions and its
  limits. Update it whenever a module is added or a key assumption changes.
- The "Draft, not reviewed" bar stays visible while scrolling. The share
  slider starts at 5 % (Florian, 2026-12-17).
- Every chart has a PNG download (Florian, 2026-12-17). The PNG carries the
  chart's title with the share of animal protein replaced, the scenario
  settings (mix, livestock exports, country, base years), the legend and the
  chart's sources. Every chart also has a CSV download of the numbers behind
  it, with the scenario settings and sources in every row (Florian,
  2026-12-18).
- Plain text on the site (Florian, 2026-12-18): state what is, no
  flourish. No "GIE Foundation · Model explorer" label in the header. The
  method page has the sections Objectives, Model workflow, Key assumptions,
  Limitations and Data.

---

## 9. Order of work

Within each step, stop after every module for Florian's confirmation (section 2,
rule 2), and commit it if he doesn't critique it (rule 3). The step's check-in
is where Florian also signs off on the topic named.

| Step | Modules | Target | Done when | Check-in topic |
|---|---|---|---|---|
| 1 | Repo skeleton (layout, `.gitignore`, `plot_style.py`), `download.py`, `trade_network.py`, `baseline.py` | before Christmas | re-export check passes; US baseline matches FAO/USDA | baseline numbers + item grouping |
| 2 | `diet.py`, `production.py` (share scenarios), `notebooks.py` + first template | end of December | 0–100 % curves for land and feed; scenario notebooks generate | livestock and feed assumptions |
| 3 | `inputs.py`, `trade.py`, `dependency.py` | ~10 January | risk-weighted dependency for baseline and scenarios | risk index results + IFPRI check |
| 4 | `impacts.py`, first figures for sections II–IV | ~17 January | all headline numbers for the share scenarios | headline numbers |
| 5 | `shocks.py`, `buffer.py` | ~24 January | three shocks + buffer table | shock results |
| 6 | guideline diet and policy lever rows in the CSVs, `grid.py`, `docs/` | ~31 January | web tool runs locally; every named scenario has a notebook | web tool |
| 7 | polished figures, methods notes for the annex | February | | |

If time runs short: drop the gas-spike pass-through to energy (keep fertilizer),
reduce `buffer.py` to size plus literature on speed, and skip the alignment-only
variant outputs (keep the combined index).

### Open points to raise with Florian early

1. GitHub account or organization for the draft site.
2. ~~Whether aquatic products count as "animal protein"~~ Decided 2026-12-17:
   yes, fish counts (`context/model_assumptions.md` D6).
3. ~~The proportional reading of "production and imports fall with demand"~~
   Decided 2026-12-17: proportional (D4).
4. Preferred sources for resilient food costs.
5. Brazil soy shock: the US effect runs mostly through prices. Is that framing
   fine, or should the shock be framed globally?
6. Whether to commit the generated scenario notebooks with their outputs, so
   GitHub shows them (default: yes, if their size stays small).

### Ideas for later

- **Affordability** (Florian, 2026-12-18): what price shocks do to
  families' food budgets, raised by Tilt and the Protein Project. Likely
  fits the gas and Brazil soy shocks (`shocks.py`) and the money section
  (`impacts.py`). Scope to decide with Florian.

- **Figure: global decrease in imports** (Florian, 2026-12-15): a final figure
  showing how much imports from all countries decrease globally. To confirm
  when building `figures.py`: decrease by supplying country (e.g. a world
  map of how much US imports from each country fall under the scenarios), or
  the decrease in imports across all countries if every country shifts.

---

## 10. Writing (paper text, figure titles, README, web copy)

Follow the GIE Foundation house voice (style guide section 10). The essentials:

- Write *GIE Foundation*, never an abbreviation of it or the full name.
- American English (-ize/-yze). "We" as the institution. Plain and direct, and
  take a position.
- Headings are claims or plain questions in sentence case. No "Topic: subtitle"
  pattern.
- Every number gets context and an author-date source with DOI/URL.
- Numbers: a space before % (`48 %`), `~` for approximations, `×` for multiples,
  en dash for ranges (`1–2 years`).
- Hedge where the evidence is thin, not everywhere. Name limits where they
  matter.
- Avoid AI-sounding words and patterns: crucial, landscape, lens, delve,
  underscores, profound, pivotal, nuanced, navigate, robust (unless statistical),
  Moreover, Furthermore, Additionally, Importantly, "In short", "not only … but
  also", "it's not X, it's Y". No aphorisms, dramatic colons or em-dash pivots,
  or three-part slogans.
- Test for every paragraph: *would a careful researcher say this out loud to a
  minister?*

---

## Resolved conflicts (decided by Florian, 2026-12-15)

| Topic | Sources disagreed | Decision |
|---|---|---|
| Testing | Template: pytest for every function. Spec/style guide: no unit tests, visual checks | Both: pytest for calculation functions, plus sanity printouts and figures (section 5) |
| Plot style | Template: violet `scientific.mplstyle` (missing). Repo: berry `scientific_v2.mplstyle`. Spec: GIE style | GIE style only (section 7). `scientific_v2.mplstyle` is replaced in step 1 |
| Check-ins | Template: after every module. Spec: after each of 7 steps | After every module (section 2) |
| Repo | Spec: new `fsns-model/` folder, commit `uv.lock`, `site/`. Template: ignores `uv.lock` and `/site` | This repo, spec layout. Commit `uv.lock` and `docs/` (section 6) |
| Maps | Template: Winkel Tripel. Style guide: Winkel Tripel or Equal Earth | Winkel Tripel only, in GIE colors (section 7) |
| `assumptions.txt` | Spec points to a file outside the repo | Now in `context/` |
| Folder names | Spec: `docs/` for context documents, `site/` for the web tool | Florian, 2026-12-17: context documents live in `context/`, the web tool in `docs/`, so GitHub Pages can serve it from the main branch. Older paths in `context/repo_build_spec.md` mean these folders |
| Substitute mix | Spec: three presets (pulse-heavy, balanced, soy-heavy) | Current proportions of protein-rich plant foods in the country; EAT-Lancet proportions added 2026-12-17 (section 3) |
| Scenario format | Spec: `scenarios.yaml` | Editable CSVs in `config/scenarios/` |
| Scenario notebooks | Not in the spec | One generated notebook per named scenario (section 4); the sweep notebook was dropped on 2026-12-17 because the web tool covers the slider |
