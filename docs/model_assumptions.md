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
| D2 | **Two substitute mixes**, both run over the full 0–100 % sweep: (1) the protein-rich plant foods the country already eats (pulses, soy foods, groundnuts, tree nuts, seeds) in their **current proportions**; (2) the **EAT-Lancet** proportions of the same foods (Willett et al. 2019: beans, lentils, peas 50 g; soy foods 25 g; peanuts 25 g; tree nuts 25 g per day). Cereals are excluded. | Current habits are the most defensible default, but leave out almost all soy (B4); the guideline mix shows a soy-richer shift from a published source. Including cereals would turn replaced meat mostly into wheat. | Decided (2026-12-15); EAT-Lancet mix added (2026-12-17) | `config/scenarios/substitute_mixes.csv`, `diet.py` (step 2) |
| D3 | Substitutes are **grown domestically**. | The paper asks whether a plant-protein shift reduces exposure; importing the substitutes would defeat the purpose. | Build spec | `production.py` (step 2) |
| D4 | Livestock production **falls with domestic demand**, reducing domestic production and imports in proportion to their current shares. Exports stay at baseline. | Our reading of the build spec. Alternatives considered: US farms absorb the drop first (more freed feed land), or imports fall first (meat import dependency falls fastest). | Decided (2026-12-17) | `production.py` (step 2) |
| D5 | Freed feed land grows the substitutes; any land left over leaves production. | Simplest consistent land rule; avoids assuming new uses. | Build spec | `production.py` (step 2) |
| D6 | Fish and seafood **count as animal protein** and are replaced in the same proportion as meat, dairy and eggs (`include_aquatic: true` in every sweep row). Named scenarios set it per row. | Fish is a large, import-heavy part of US animal protein. Replacing wild catch frees no cropland, so its effect shows in trade, not land. Overrides the build spec default (`false`). | Decided (2026-12-17) | `config/scenarios/share_sweep.csv`, `scenarios.csv` |
| D7 | Scenarios are defined only in the CSV files in `config/scenarios/`; the slider runs from 0 to 100 % in steps of 5 %. | Anyone can edit them; every change shows in git. | Decided (2026-12-15) | `config/scenarios/` |
| D8 | Fish and seafood trade by partner is **not in FAOSTAT's trade matrix**, so it needs another source before fish can enter dependency (D6). CEPII BACI (HS chapter 03, already downloaded) is the candidate. | Found while building farm-origin tracing. | Decided (2026-12-17): **FAO FishStat** trade statistics; note it is importer-reported, unlike the crop trade (to build in step 3) | `trade.py` (step 3) |

## Baseline

| # | Assumption | Why | Status | Where |
|---|---|---|---|---|
| B1 | Food groups follow FAO's own food balance aggregates: butter and cream count as animal fats, honey is not an animal product, fish oils and aquatic animals form the aquatic group, aquatic plants count as plants. FAO's totals (e.g. Meat, Pulses, Grand Total) are never summed with items. | Reuses FAO's definitions; the sum of items equals FAO's grand total (US: 122.7 g protein, 3,913 kcal per person and day). | Decided (2026-12-17): keep FAO's grouping | `config/fbs_groups.csv` |
| B2 | **Groundnuts** belong to the substitute mix. | Eaten like nuts; botanically a legume. US: 36 % of the mix by protein. | Decided (2026-12-17) | `config/fbs_groups.csv` |
| B3 | Of the oilseeds eaten as food, **sunflower, rape and mustard, sesame and other oilcrops** belong to the mix; coconuts and olives do not. | Seeds, not fruits. US: 5 % of the mix by protein. | Decided (2026-12-17) | `config/fbs_groups.csv` |
| B4 | FAOSTAT records almost no soy eaten as food (US: 0.02 g protein per person and day); isolates, concentrates, textured soy and soy milk are missing. The current mix adds **1.5 g/day** of soy protein (US), the midpoint of the Soy Nutrition Institute's 1–2 g estimate. This shifts the US mix from 37 % pulses, 36 % groundnuts, 21 % tree nuts, 5 % seeds, 0.3 % soy to 30 % pulses, 29 % groundnuts, 19 % soy, 17 % tree nuts, 4 % seeds. The added soy enters only the mix shares, not the food balance totals. | No peer-reviewed measured US figure was found. The source is soy-industry linked; Messina et al. 2022 (doi:10.3389/fnut.2022.970364) report US isoflavone intake below 3 mg/day, which implies below ~1 g/day. | Decided (2026-12-17) | `config/parameters.yaml`, `src/baseline.py` (`current_mix`) |
| B6 | EAT-Lancet mix: **totals from the 2025 update** (legumes 75 g, tree nuts and peanuts 50 g per day; Rockström et al. 2025, doi:10.1016/S0140-6736(25)01201-2, Summary for and with Policymakers, Fig. 1, in `docs/`), **split as in 2019** (soy foods 25 g of the legumes, peanuts and tree nuts 25 g each; Willett et al. 2019 via the Harvard Nutrition Source summary). Grams become protein with one **USDA FoodData Central** value per group, the unweighted mean of listed foods (pulses 22.95, soybeans 36.5, peanuts 25.8, tree nuts 16.79 g/100 g). Resulting mix by protein: 37 % pulses, 29 % soy, 21 % groundnuts, 13 % tree nuts. | The 2025 summary has no soy row and no peanut/tree-nut split; the 2019 split has the same totals. FAOSTAT's protein per tonne of tree nuts (~5 %) looks like in-shell weight. | Decided (2026-12-17) | `config/scenarios/substitute_mixes.csv`, `config/parameters.yaml` (`protein_content_*`) |
| B5 | Base-year values are the mean of the three years; a year without a FAOSTAT row counts as zero. | FAOSTAT leaves out zero rows. | Decided alone: cannot change results meaningfully | `src/baseline.py` (`average_years`) |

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
| T7 | **Farm origin as far as the data allows:** imports are traced to the country that grew the crop, not the country that processed it. | What matters for resilience is whose harvest the country depends on (e.g. EU soy cake crushed from Brazilian beans). | Decided (2026-12-15) | `src/trade_network.py` (`farm_origin`) |
| T8 | Processors use their **national supply mix**: a processed product's farm origins equal those of the raw crop available in the processing country. | Same proportional-mixing logic as T2, applied one step further; needs no extraction rates. | Decided (2026-12-17) | `src/trade_network.py` (`processor_mix`, `farm_origin`) |
| T9 | Product-to-crop links (e.g. soy cake → soybeans, beer → malt → barley) come from FAO's *Technical Conversion Factors* and the FAOSTAT item definitions, kept in an editable CSV with a source on every row. **Every FAOSTAT processed item** is linked, not only those the US imports, so Germany and the EU need no additions. | No machine-readable FAO commodity tree exists. | Decided (2026-12-17) | `config/commodity_tree.csv` (280 items), checked by `src/commodity_tree.py` |
| T10 | Mixed products without a single parent crop (food preparations, pastry, compound feed, pet food) are assigned to their **main ingredient crop** (e.g. pastry → wheat) in the commodity tree and traced like single-crop products. Each assignment is flagged as a judgment in the CSV. | Traces these ~4–8 % of US import tonnage to the farm without sourcing full recipes. | Decided (2026-12-17): all 20 assignments accepted as listed | `config/commodity_tree.csv` (`link = main_ingredient`) |
| T11 | Meat counts at the **country of slaughter**. | FAOSTAT counts live animals in head and does not link them to meat, so cattle raised in Mexico and slaughtered in the US count as US meat. The supplier is the country whose exports can be cut off. Feed exposure of livestock is counted where feed enters the model (`production.py`, Brazil soy shock), not in trade attribution. Alternatives considered: splitting by live animal trade with carcass weights, and crediting meat to its feed origin. Offal, slaughter fats and hides also count at the slaughter country; cuts and meat preparations are traced to the meat available where they are made. | Decided (2026-12-17) | `config/commodity_tree.csv` (meat has no parent) |
| T12 | Rice uses milled-rice production from FAOSTAT's supply-utilization accounts, the same unit as rice trade. | Trade is recorded in milled equivalent, production as paddy; this avoids a conversion factor. | Decided (2026-12-17) | `src/trade_network.py` (`combine_production`) |
| T13 | Traded items **without production data** in the base years are **left out** of the trade table. Their reported imports are printed so the gap stays visible. | The re-export correction needs production. US 2021–2023: 5.96 Mt/yr of 79.9 Mt reported (7.5 %), mostly food preparations n.e.c. (2.54 Mt/yr; FAOSTAT records its production for one country, up to 2021), natural rubber in other forms (0.89), pet food (0.41), hay, food wastes, compound feed, live animals reported in tonnes, hides and tobacco products. | Decided (2026-12-17) | `src/trade_network.py` (`tradable_items`, `left_out_imports`) |
| T14 | Product from a processing country with **no supply of the parent crop** is reported as partner `untraced` in the farm-origin result. The untraced share carries on down chains. | Data gaps, or processing of an intermediate the tree does not list. US: 0.48 Mt/yr (0.7 % of consumed imports), mostly fruit and vegetable preparations whose parent is "other fruits/vegetables n.e.c." | Decided (2026-12-17) | `src/trade_network.py` (`processor_mix`) |
| T15 | Items made from **different crops in different countries** (raw sugar and molasses from cane or beet; glucose, isoglucose and syrups; ethyl alcohol and spirits; margarine and mixed fats; poultry and other meat preparations; pulse flours; prepared nuts) list every possible parent. In each processing country the parents are pooled by the tonnes of each available there. | Country-specific without extraction rates. Crops with different yields are mixed by raw weight. | Decided (2026-12-17); the parent lists are ours (`ASSUMPTION ..., check` in the CSV) | `config/commodity_tree.csv` (`link = alternative`) |
| T16 | FAOSTAT trade items that are **totals of other items** are dropped: item 30, rice in milled equivalent (US 2022: 1,229 kt against 1,233 kt for the rice items summed). | Avoids counting rice twice. | Decided alone: removes a duplicate | `config/trade_items.yaml` |
| T17 | Only **imported** processed products are traced to the farm. Products made at home from imported crops are not, and a country's own crops processed abroad and imported back show as partner = the country itself (US: 1.38 Mt/yr, mostly Mexican beer and pastry from US barley and wheat). | Domestic processing of imported crops is already counted as imports of those crops; tracing it again would count it twice. | Decided (2026-12-17): these imports stay in the trade table but are **left out of import dependency**, since the country grew the crop (to implement in `dependency.py`, step 3) | `src/trade_network.py` (`farm_origin_imports`) |
| T18 | Farm-origin imports are in **tonnes of the traded product**, not of the crop (no extraction rates). Heavy products such as beer (3.6 Mt/yr from Mexico) and soft drinks therefore weigh much more than their crop content. | Follows from T8. `dependency.py` aggregates by protein and calories, where water-heavy products count little. | Decided (2026-12-17): fine as is; items are converted only where they are added up | `data/processed/trade_imports_<ISO3>.csv` |
| T19 | Crops and animal products that are **not eaten** (tobacco, rubber, fibre crops, cotton lint, wool, silk, beeswax, pyrethrum) are **dropped from trade**, so dependency covers food and feed only. US: 0.25 Mt/yr of imports consumed. | The paper is about food dependency. | Decided (2026-12-17) | `config/trade_items.yaml` (`non_food`) |

## Dependency and risk

| # | Assumption | Why | Status | Where |
|---|---|---|---|---|
| R1 | Partner risk combines **WGI Political Stability** and **UN General Assembly voting distance** to the home country. | Governance and geopolitical alignment, adapted from the EU critical raw materials method. | Build spec | `dependency.py` (step 3) |
| R2 | A partner's risk is the **worse of its two scores** (governance or alignment), r = max(r_gov, r_align); no weights. Each component is also reported alone. | Either kind of risk alone can cut supply, so one should not dilute the other. Overrides the build spec's 0.5/0.5 weighting (5.8). | Decided (2026-12-17) | `dependency.py` (step 3) |
| R3 | Countries in the **top quarter** of all countries by risk score count as high risk. The continuous risk-weighted share is reported as well. | Overrides the build spec's top third (5.8). | Decided (2026-12-17) | `config/parameters.yaml` (`high_risk_quantile`) |
| R4 | The IFPRI export-restriction tracker is used only to validate the risk index, not in it. | Keeps the index independent of the events used to test it. | Build spec | `dependency.py` (step 3) |
