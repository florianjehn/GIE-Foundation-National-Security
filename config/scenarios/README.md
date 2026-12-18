# Scenarios

Every diet scenario the model runs is defined in the CSV files in this folder.
Anyone can edit them in Excel, LibreOffice or a text editor. Save as CSV
(comma-separated, UTF-8), keep the header row, and then run the model. A
check stops the run with a clear message if a row is incomplete or refers to
something that does not exist.

Every number needs a source. If you don't have one yet, write
`ASSUMPTION, ask Florian` in the source column.

## What replaces the animal protein

Animal protein is replaced on a protein basis by protein-rich plant foods
(pulses, soybeans, groundnuts, tree nuts and seeds), grown domestically. Two
mixes set their proportions; every scenario and slider row names one in its
`mix` column:

- `current`: the proportions the country eats today, from the FAOSTAT food
  balance, plus soy protein that FAOSTAT does not record as soybeans
  (`soy_food_protein_outside_fao_<ISO3>` in `config/parameters.yaml`). It is
  computed by the model and not edited here.
- A guideline mix defined in `substitute_mixes.csv`, e.g. `eat_lancet`.

## `substitute_mixes.csv`: guideline mixes

One row per mix and food group. The model converts the amounts to protein
and uses the protein shares as the mix.

| Column | Meaning |
|---|---|
| `mix` | mix name, used in the `mix` column of the other files (`current` is reserved) |
| `group` | a `plant_protein` group from `config/fbs_groups.csv` |
| `g_per_day` | amount in the guideline (g per person per day) |
| `source` | the guideline publication |
| `note` | optional |

## `scenarios.csv`: the named scenarios

One row per scenario. Each row belongs to one country, gets its own notebook
in `notebooks/scenarios/` and appears as a button above the slider in the web
tool when that country is shown. A country without rows shows only the slider.

| Column | Meaning |
|---|---|
| `id` | short unique name, lowercase with underscores, e.g. `half_replaced` |
| `country` | ISO3 code of the country the scenario is for, e.g. `USA`; must be in `config/countries.yaml` |
| `name` | readable name for figures and the web tool |
| `type` | `share`, `guideline_diet` or `policy_lever` |
| `share` | for `share` only: fraction of animal protein replaced, 0 to 1 |
| `reference` | for `guideline_diet`: a `diet` in `guideline_diets.csv`; for `policy_lever`: an `id` in `policy_levers.csv`, or several joined with `+` to run them together (their shares add up), e.g. `us_school_lunches+us_military_garrison` |
| `include_aquatic` | `true` to count fish and seafood as animal protein and replace them too, `false` to replace only land-animal protein |
| `mix` | the substitute mix: `current` or a mix in `substitute_mixes.csv` |
| `stop_livestock_exports` | `true` to also stop all exports of land-animal products (domestic production falls by the exports), `false` to keep exports at today's level |
| `description` | one sentence on what the scenario represents |
| `source` | where the scenario comes from |

## `policy_levers.csv`: policy levers

One row per lever. The model turns each into a national-equivalent share:
meals per year × animal protein per meal × shift share, divided by the
country's yearly supply of the animal protein replaced (FAOSTAT food supply).
A lever runs once a row in `scenarios.csv` of type `policy_lever` names it;
that row sets the country, mix and the other switches. The current rows are
placeholders from the GIE Foundation strategy (December 2026) until the
policy map arrives; the protein per meal is marked `ASSUMPTION, ask Florian`.

| Column | Meaning |
|---|---|
| `id`, `name` | unique short name and readable name |
| `meals_per_year` | meals affected per year (meals) |
| `animal_protein_g_per_meal` | animal protein in one such meal (g) |
| `shift_share` | fraction of that protein shifted to plants, 0 to 1 |
| `source` | where the numbers come from |
| `note` | optional |

## `guideline_diets.csv`: guideline diets

One row per diet and food group, e.g. the EAT-Lancet reference diet.

| Column | Meaning |
|---|---|
| `diet` | diet name, used as `reference` in `scenarios.csv` |
| `food_group` | food group as named in the guideline |
| `g_per_day` | recommended intake (g per person per day) |
| `source` | the guideline publication |

## `share_sweep.csv`: the web tool slider

One slider position per row. The model runs every row for the web tool. Add a
row to add a slider position. The sweep covers 0–100 % in 1 % steps: the
slider shows 1–10 % by default and 1–100 % under the extended options
(Florian, 2026-12-18); 0 % is today's diet.

| Column | Meaning |
|---|---|
| `share` | fraction of animal protein replaced, 0 to 1 |
| `include_aquatic` | as in `scenarios.csv`; `true` in every row (fish counts as animal protein, decided 2026-12-17) |
| `mix` | as in `scenarios.csv`; every share runs with `current` and with `eat_lancet` (decided 2026-12-17) |
| `stop_livestock_exports` | as in `scenarios.csv`; every share and mix runs with exports kept and stopped (decided 2026-12-17) |
