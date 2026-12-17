# Scenarios

Every diet scenario the model runs is defined in the CSV files in this folder.
Anyone can edit them in Excel, LibreOffice or a text editor. Save as CSV
(comma-separated, UTF-8), keep the header row, and then run the model. A
check stops the run with a clear message if a row is incomplete or refers to
something that does not exist.

Every number needs a source. If you don't have one yet, write
`ASSUMPTION, ask Florian` in the source column.

## What replaces the animal protein

There is one substitute mix and it is not edited here. The model replaces
animal protein with the protein-rich plant foods the country already eats
(pulses, soy foods, nuts and seeds), keeping their current proportions from the
FAOSTAT food balance. It assumes they are grown domestically.

## `scenarios.csv`: the named scenarios

One row per scenario. Each row gets its own notebook in `notebooks/scenarios/`.

| Column | Meaning |
|---|---|
| `id` | short unique name, lowercase with underscores, e.g. `half_replaced` |
| `name` | readable name for figures and the web tool |
| `type` | `share`, `guideline_diet` or `policy_lever` |
| `share` | for `share` only: fraction of animal protein replaced, 0 to 1 |
| `reference` | for `guideline_diet`: a `diet` in `guideline_diets.csv`; for `policy_lever`: an `id` in `policy_levers.csv` |
| `include_aquatic` | `true` to count fish and seafood as animal protein and replace them too, `false` to replace only land-animal protein |
| `description` | one sentence on what the scenario represents |
| `source` | where the scenario comes from |

## `policy_levers.csv`: policy levers

One row per lever. The model turns each into a national-equivalent share:
meals per year × animal protein per meal × shift share.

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

One slider position per row. The model runs every row for the web tool and
the sweep notebook. Add a row to add a slider position.

| Column | Meaning |
|---|---|
| `share` | fraction of animal protein replaced, 0 to 1 |
| `include_aquatic` | as in `scenarios.csv`; `true` in every row (fish counts as animal protein, decided 2026-12-17) |
