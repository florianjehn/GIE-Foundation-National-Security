# Model assumptions

Every assumption in the model that could meaningfully change its results: what
we assume, why, who decided it, and where it lives in the repo. Numbers with
their sources live in `config/parameters.yaml`; this file explains the choices
behind them.

Status:
- **Decided:** confirmed by Florian (date given).
- **Build spec:** fixed in `docs/repo_build_spec.md`, section 2, and not
  re-opened.
- **Proposed:** in use or planned, awaiting Florian's confirmation.
- **Open:** not yet decided; the model uses the default shown.

Keep this file current: add an entry in the same change that introduces an
assumption, and update the status when it is decided.

## Scope

| # | Assumption | Why | Status | Where |
|---|---|---|---|---|
| S1 | Open data only; no licensed datasets. | Results must be reproducible and publishable. | Build spec | `config/sources.yaml` |
| S2 | National averages; no sub-national units yet. | Keeps the model tractable for the February 2027 deadline. Order: US, then Germany/EU, then sub-national. | Build spec | whole model |
| S3 | No full economic equilibrium model. Prices only enter through parameterized elasticities in the shocks. | Equilibrium modelling is out of reach for the timeline and not needed for the paper's argument. | Build spec | `shocks.py` (step 5) |
| S4 | No feed additives (lysine, amino acids, veterinary drugs). | Out of scope by decision. | Build spec | `inputs.py` (step 3) |
| S5 | Exactly three shocks: fertilizer exports from Russia, Belarus and China stop; natural gas price spike; Brazil stops soy exports. | The most relevant input and trade risks for the US food system. | Build spec | `shocks.py` (step 5) |
| S6 | Health effects are scaled from published estimates (Springmann et al.), not modelled. | A full comparative risk assessment is beyond scope; labelled as an estimate from the literature. | Build spec | `impacts.py` (step 4) |

## Diet scenarios

| # | Assumption | Why | Status | Where |
|---|---|---|---|---|
| D1 | Animal protein is replaced **on a protein basis**; the calorie change is reported, not held constant. | Protein is what the policy debate is about; holding calories constant would add a second, arbitrary substitution. | Build spec | `diet.py` (step 2) |
| D2 | **One substitute mix:** the protein-rich plant foods the country already eats (pulses, soy foods, nuts and seeds), in their **current proportions**. Cereals are excluded. | Avoids inventing mixes. Following current habits is the most defensible default. Including cereals would turn replaced meat mostly into wheat. | Decided (2026-12-15) | `diet.py` (step 2) |
| D3 | Substitutes are **grown domestically**. | The paper asks whether a plant-protein shift reduces exposure; importing the substitutes would defeat the purpose. | Build spec | `production.py` (step 2) |
| D4 | Livestock production **falls with domestic demand**, reducing domestic production and imports in proportion to their current shares. Exports stay at baseline. | Our reading of the build spec. The alternative (US keeps producing and exports more) is a different scenario. | Proposed (build spec 5.5, raise at step 2 check-in) | `production.py` (step 2) |
| D5 | Freed feed land grows the substitutes; any land left over leaves production. | Simplest consistent land rule; avoids assuming new uses. | Build spec | `production.py` (step 2) |
| D6 | Fish and seafood are **not** replaced by default (`include_aquatic: false`). | Build spec default; can be switched per scenario in `scenarios.csv`. | Open | `config/scenarios/scenarios.csv` |
| D7 | Scenarios are defined only in the CSV files in `config/scenarios/`; the slider runs from 0 to 100 % in steps of 5 %. | Anyone can edit them; every change shows in git. | Decided (2026-12-15) | `config/scenarios/` |

## Data

| # | Assumption | Why | Status | Where |
|---|---|---|---|---|
| A1 | **Base years 2021–2023**, averaged. | Latest years complete in FAOSTAT food balances, production and trade. 2024 trade is incomplete: 117 reporting exporters against 152 in 2023 (Vietnam missing). | Decided (2026-12-15) | `config/countries.yaml` |
| A2 | Countries are matched by **M49 = ISO 3166 numeric** code. Regional totals, FAO's "China" total (M49 159) and dissolved states are dropped. | Exact matching without name lists; avoids double counting China with mainland China, Taiwan, Hong Kong and Macao. | Proposed | `src/trade_network.py` (`m49_to_iso3`) |
| A3 | Latest releases as of 2026-12-15: WGI 2026, UN ideal points 1946–2025 (Dataverse v39), BACI HS17 V202601. | Most recent available; files and hashes are recorded in `data/raw/README.md`. | Proposed | `config/sources.yaml` |

## Trade and origin

| # | Assumption | Why | Status | Where |
|---|---|---|---|---|
| T1 | Bilateral trade as **reported by exporters** (FAOSTAT). | Gives one consistent global matrix and matches pytradeshifts and Croft et al. For US imports 2021–2023 it differs from importer reports by 2 % in total and 3 % for the median item. | Decided (2026-12-15) | `src/trade_network.py` (`load_exports`) |
| T2 | **Re-export correction** (Croft et al. 2018): imports and domestic production mix, and exports are drawn proportionally from both. Trade is attributed to the producing country. | Transit hubs otherwise look like suppliers. Matches pytradeshifts to 1.5 × 10⁻⁸ t. | Build spec | `src/trade_network.py` (`correct_reexports`) |
| T3 | **Dependency headline = imports consumed in the country**, by producing country. Gross imports are reported beside it. | Answers "how much of what people eat comes from abroad". Effect is large: the US consumes 58 % of its wheat imports, 54 % of soybean, 49 % of chickpea and 27 % of lentil imports; the rest is re-exported. | Decided (2026-12-15) | `trade_imports_<ISO3>.csv`, `dependency.py` (step 3) |
| T4 | **Prebalancing:** exports above production plus imports are scaled down until they fit. Exporters without recorded production lose their exports. | Required by the correction method. Under 1 % for the main crops, but e.g. 100 % of US imports of "Whey, condensed", because FAOSTAT lacks whey production for its exporters. | Build spec | `src/trade_network.py` (`prebalance`) |
| T5 | Trade that no producing country can reach (loops among non-producers) is dropped. | It has no origin to trace and made 6 of 666 item-years unsolvable; volumes are below 0.001 t. | Decided alone: cannot change results meaningfully | `src/trade_network.py` (`drop_unsupplied_flows`) |
| T6 | Corrected flows below 0.001 t are set to zero; prebalancing tolerates 0.001 t. | Thresholds of the original method (Croft et al. 2018). | Build spec | `config/parameters.yaml` |
| T7 | **Farm origin as far as the data allows:** imports are traced to the country that grew the crop, not the country that processed it. | What matters for resilience is whose harvest the country depends on (e.g. EU soy cake crushed from Brazilian beans). | Decided (2026-12-15) | `src/trade_network.py` (in progress) |
| T8 | Processors use their **national supply mix**: a processed product's farm origins equal those of the raw crop available in the processing country. | Same proportional-mixing logic as T2, applied one step further; needs no extraction rates. | Proposed | planned |
| T9 | Product-to-crop links (e.g. soy cake → soybeans, beer → malt → barley) come from FAO's *Technical Conversion Factors* and the FAOSTAT item definitions, kept in an editable CSV. | No machine-readable FAO commodity tree exists. | Proposed | planned: `config/commodity_tree.csv` |
| T10 | Mixed products without a single parent crop (food preparations, pastry, compound feed, pet food) keep the **processing country** as origin and are flagged. | No defensible way to split them; about 4–8 % of US import tonnage. | Proposed | planned |
| T11 | Meat counts at the **country of slaughter**. | FAOSTAT counts live animals in head and does not link them to meat, so cattle raised in Mexico and slaughtered in the US count as US meat. | Proposed | planned |
| T12 | Rice uses milled-rice production from FAOSTAT's supply-utilization accounts, the same unit as rice trade. | Trade is recorded in milled equivalent, production as paddy; this avoids a conversion factor. | Proposed | planned |

## Dependency and risk

| # | Assumption | Why | Status | Where |
|---|---|---|---|---|
| R1 | Partner risk combines **WGI Political Stability** and **UN General Assembly voting distance** to the home country. | Governance and geopolitical alignment, adapted from the EU critical raw materials method. | Build spec | `dependency.py` (step 3) |
| R2 | Equal weights, 0.5 governance and 0.5 alignment. | No basis for other weights; each component is also reported alone. | Proposed (`ASSUMPTION, ask Florian`) | `config/parameters.yaml` |
| R3 | Partners in the **top third** of the combined risk score count as high risk. | Build spec default threshold. | Proposed (`ASSUMPTION, ask Florian`) | `config/parameters.yaml` |
| R4 | The IFPRI export-restriction tracker is used only to validate the risk index, not in it. | Keeps the index independent of the events used to test it. | Build spec | `dependency.py` (step 3) |
