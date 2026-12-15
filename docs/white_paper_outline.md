# Food Security is National Security: rough outline

*Food security is national security: increasing resilience with plant protein*
GIE Foundation · 2026-12-11

Written in the GIE Foundation house voice (`style_guide.md`): "we", American English, headings as claims or plain questions, author-date references, figures in GIE chart colors.

## Part 1: The white paper

**Summary**: main claim, 4–6 headline numbers, numbered top policy asks

**I. The world is getting less stable**
- Open with a concrete event, e.g. fertilizer prices after the 2022 invasion of Ukraine
- Recent food shocks: COVID, avian flu, Red Sea shipping
- We see no sign this calms down soon (context figure: Caldara & Iacoviello geopolitical risk index)
- The US already treats food as security, but only on the supply side

**II. How far does US food travel?**
- Baseline: what the US eats, produces and imports
- Inputs and their origin: fertilizer (N, P, K, gas), pesticides, energy
- Dependency: import share, supplier concentration (HHI), share weighted by geopolitical risk
- Supplier risk = World Bank governance indicators (political stability) + distance from the US in UN General Assembly voting (alignment); method adapted from the EU critical raw materials assessment
- Check: suppliers that restricted food or fertilizer exports since 2022 (IFPRI tracker) should score high
- Headline: imports from high-risk suppliers

**III. Animal protein is the weak spot**
- Feed conversion; share of land, fertilizer, pesticides and energy going to feed
- The catch: the US grows its own feed, so the exposure sits mostly in inputs

**IV. What changes with more plant protein?**
- Diet scenarios: policy levers, guideline diets, 0–100 % range
- Assumptions: domestic substitute mix; livestock falls with demand; freed land grows the substitutes
- Results: food, imports and dependency, inputs, money, emissions, health (health scaled from published studies)

**V. What happens when things go wrong?**
- Three stress tests, each run under the baseline diet and the diet scenarios:
  - Fertilizer exports from Russia, Belarus and China stop
  - Natural gas price spike
  - Brazil stops soy exports
- Metric: calories, protein and cost at risk
- Counterargument, the meat buffer: how big it is, how fast it can be used, what it costs compared with grain reserves and resilient foods

**VI. Limits**: national averages, uncertain behavior change

**VII. Recommendations**: numbered, one per point, each saying who should do what, with its modelled effect
- Built from the strategy's policy mechanisms (school crediting, USDA purchasing, SNAP, Dietary Guidelines, NSS/NSPM, federal meals, states)
- Plus incentives for domestic pulse and plant protein farmers

**Conclusion** (short and literal) · **References** (author-date, DOIs) · **Annex** (methods, data, sensitivity runs) · **Briefing memo** (2 pages, written last)

## Part 2: Model pipeline

Python/uv. `baseline` → `diet` → `production` → `inputs` → `trade` (pytradeshifts) → `dependency` → `shocks` → `impacts` → `grid`

Open data only: FAOSTAT, USDA ERS/NASS, BACI/Comtrade, Poore & Nemecek, EPA social cost of carbon

## Part 3: Web tool

- Static site that looks up precomputed results, no backend
- Sliders and presets for the diet scenarios; one output panel per paper section
- GIE web tokens from `style_guide.md` (stone, teal, Roboto); the draft goes public on GitHub Pages, then moves to GIE after review

## Part 4: Timeline

| When | What |
|---|---|
| December | Repo, baseline, diet, production |
| Early January | Inputs, trade, dependency; sections II–III |
| Mid January | Impacts, shocks; section IV |
| Late January | Sections V–VII, web tool draft |
| February | Full draft to reviewers, memo |

## Open questions
- Shift size per policy lever (from Michael's policy map, January)
