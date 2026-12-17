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
| D4 | Livestock production **falls with domestic demand**, reducing domestic production and imports in proportion to their current shares. Exports stay at baseline. | Our reading of the build spec. Alternatives considered: US farms absorb the drop first (more freed feed land), or imports fall first (meat import dependency falls fastest). | Decided (2026-12-17) | `production.py` (step 2) |
| D5 | Freed feed land grows the substitutes; any land left over leaves production. | Simplest consistent land rule; avoids assuming new uses. | Build spec | `production.py` (step 2) |
| D6 | Fish and seafood **count as animal protein** and are replaced in the same proportion as meat, dairy and eggs (`include_aquatic: true` in every sweep row). Named scenarios set it per row. | Fish is a large, import-heavy part of US animal protein. Replacing wild catch frees no cropland, so its effect shows in trade, not land. Overrides the build spec default (`false`). | Decided (2026-12-17) | `config/scenarios/share_sweep.csv`, `scenarios.csv` |
| D7 | Scenarios are defined only in the CSV files in `config/scenarios/`; the slider runs from 0 to 100 % in steps of 5 %. | Anyone can edit them; every change shows in git. | Decided (2026-12-15) | `config/scenarios/` |

## Data

| # | Assumption | Why | Status | Where |
|---|---|---|---|---|
| A1 | **Base years 2021–2023**, averaged. | Latest years complete in FAOSTAT food balances, production and trade. 2024 trade is incomplete: 117 reporting exporters against 152 in 2023 (Vietnam missing). | Decided (2026-12-15) | `config/countries.yaml` |
| A2 | Countries are matched by **M49 = ISO 3166 numeric** code. Regional totals, FAO's "China" total (M49 159) and dissolved states are dropped. **Mainland China, Hong Kong and Macao are merged into one China (CHN)**; Taiwan stays separate. Trade among the three becomes internal and drops out. | Exact matching without name lists; avoids double counting through FAO's China total; Hong Kong and Macao are mostly transit hubs for mainland trade. Merged China uses mainland China's governance and alignment scores (Hong Kong and Macao grow almost no food, and only China votes in the UN). | Decided (2026-12-17); score choice decided alone | `src/trade_network.py` (`m49_to_iso3`, merge to be built) |
| A3 | Latest releases as of 2026-12-15: WGI 2026, UN ideal points 1946–2025 (Dataverse v39), BACI HS17 V202601. | Most recent available; files and hashes are recorded in `data/raw/README.md`. These releases stay **pinned for the whole paper**; a source is updated only if it publishes a correction. | Decided (2026-12-17) | `config/sources.yaml` |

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
| T8 | Processors use their **national supply mix**: a processed product's farm origins equal those of the raw crop available in the processing country. | Same proportional-mixing logic as T2, applied one step further; needs no extraction rates. | Decided (2026-12-17) | planned: `src/trade_network.py` |
| T9 | Product-to-crop links (e.g. soy cake → soybeans, beer → malt → barley) come from FAO's *Technical Conversion Factors* and the FAOSTAT item definitions, kept in an editable CSV with a source on every row. **Every FAOSTAT processed item** is linked, not only those the US imports, so Germany and the EU need no additions. | No machine-readable FAO commodity tree exists. | Decided (2026-12-17) | planned: `config/commodity_tree.csv` |
| T10 | Mixed products without a single parent crop (food preparations, pastry, compound feed, pet food) are assigned to their **main ingredient crop** (e.g. pastry → wheat) in the commodity tree and traced like single-crop products. Each assignment is flagged as a judgment in the CSV. | Traces these ~4–8 % of US import tonnage to the farm without sourcing full recipes. | Decided (2026-12-17); each assignment is listed in the module report | planned: `config/commodity_tree.csv` |
| T11 | Meat counts at the **country of slaughter**. | FAOSTAT counts live animals in head and does not link them to meat, so cattle raised in Mexico and slaughtered in the US count as US meat. The supplier is the country whose exports can be cut off. Feed exposure of livestock is counted where feed enters the model (`production.py`, Brazil soy shock), not in trade attribution. Alternatives considered: splitting by live animal trade with carcass weights, and crediting meat to its feed origin. | Decided (2026-12-17) | planned: `src/trade_network.py` |
| T12 | Rice uses milled-rice production from FAOSTAT's supply-utilization accounts, the same unit as rice trade. | Trade is recorded in milled equivalent, production as paddy; this avoids a conversion factor. | Decided (2026-12-17) | planned: `src/trade_network.py` |

## Dependency and risk

| # | Assumption | Why | Status | Where |
|---|---|---|---|---|
| R1 | Partner risk combines **WGI Political Stability** and **UN General Assembly voting distance** to the home country. | Governance and geopolitical alignment, adapted from the EU critical raw materials method. | Build spec | `dependency.py` (step 3) |
| R2 | A partner's risk is the **worse of its two scores** (governance or alignment), r = max(r_gov, r_align); no weights. Each component is also reported alone. | Either kind of risk alone can cut supply, so one should not dilute the other. Overrides the build spec's 0.5/0.5 weighting (5.8). | Decided (2026-12-17) | `dependency.py` (step 3) |
| R3 | Countries in the **top quarter** of all countries by risk score count as high risk. The continuous risk-weighted share is reported as well. | Overrides the build spec's top third (5.8). | Decided (2026-12-17) | `config/parameters.yaml` (`high_risk_quantile`) |
| R4 | The IFPRI export-restriction tracker is used only to validate the risk index, not in it. | Keeps the index independent of the events used to test it. | Build spec | `dependency.py` (step 3) |
