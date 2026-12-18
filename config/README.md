# Config

Everything the model reads besides data. Numbers with units and sources live
in `parameters.yaml`; scenarios in `scenarios/` (see its README). This file
documents the other hand-edited files.

| File | What it holds |
|---|---|
| `parameters.yaml` | every number the model uses, with unit and source |
| `countries.yaml` | per country: ISO3 code, base years, alignment reference |
| `sources.yaml` | every raw download: URL, file, license, modules that read it |
| `hs_codes.yaml` | HS codes for fertilizer, pesticide and energy inputs |
| `fbs_groups.csv` | the group and category of every FAOSTAT food balance item |
| `fbs_crops.csv` | which FAOSTAT crops make up each food balance item (for areas and yields) |
| `commodity_tree.csv` | which crop or livestock product each processed food is made from |
| `animal_counts.csv` | which FAOSTAT head count (animals slaughtered, laying hens, milk animals) belongs to each livestock food balance item, for the animals spared (`src/animals.py`) |
| `country_merges.yaml` | areas FAOSTAT reports separately that count as one country |
| `trade_items.yaml` | FAOSTAT trade items dropped: totals of other items, and items that are not eaten |
| `scenarios/` | the diet scenarios (own README) |

## `commodity_tree.csv`: what processed foods are made from

FAOSTAT records a processed product (soy cake, beer, orange juice) under the
country that processed it. To find where its crop was grown, the model needs
to know what each product is made from. FAO publishes no machine-readable
table of this, so we keep one by hand. `src/commodity_tree.py` checks it
before every run and reports problems with the spreadsheet row.

A product's farm origins in a processing country are taken to be those of
the parent crop available there (context/model_assumptions.md, T8). Items
without a row are roots: crops, and meat, offal, slaughter fats and hides,
which count at the country of slaughter (T11).

One row per item and parent. Items made from different crops in different
countries (raw sugar from cane or beet) have one row per possible parent;
the model pools them by the tonnes of each available in the processing
country (T15).

| Column | Meaning |
|---|---|
| `item_code` | FAOSTAT item code of the processed product |
| `item` | its FAOSTAT name, for reading |
| `parent_code` | FAOSTAT item code of what it is made from |
| `parent` | its FAOSTAT name, for reading |
| `link` | `product`: made from this one parent; `main_ingredient`: a mixed product traced through its main ingredient (T10); `alternative`: one of several possible parents (two or more rows) |
| `source` | `FAO 2000 (TCF)`: the product is listed under its parent in FAO's *Technical Conversion Factors for Agricultural Commodities* (https://www.fao.org/fileadmin/templates/ess/documents/methodology/tcf.pdf); `FAOSTAT item name`: the item's name says what it is made from; `ASSUMPTION ...`: our judgment, to be checked |
| `note` | optional explanation |

Codes must be items with FAOSTAT production (QCL or SCL) in some year, every
item has either one `product`/`main_ingredient` row or two or more
`alternative` rows, and no item may be its own ancestor.

## `fbs_groups.csv`: food groups

One row per FAOSTAT food balance item. `src/baseline.py` stops if the data
has an item that is not listed.

| Column | Meaning |
|---|---|
| `item_code`, `item` | FAOSTAT food balance item |
| `group` | finer group for reporting, e.g. `poultry_meat`, `pulses`, `seeds` |
| `category` | `land_animal` and `aquatic`: animal protein that the scenarios replace (D6); `plant_protein`: the substitute mix (D2, B2, B3); `rest`: everything else; `aggregate`: an FAO total of other items, never summed; `population` |
| `note` | why an item sits where it does, where that is not obvious |

## `fbs_crops.csv`: crops behind food balance items

One row per food balance item and FAOSTAT crop, e.g. Nuts and products →
almonds, walnuts, pistachios. Used to sum harvested area and production per
food group. Built from item names (D12).

| Column | Meaning |
|---|---|
| `fbs_code`, `fbs_item` | FAOSTAT food balance item |
| `crop_code`, `crop` | FAOSTAT crop (Crops and livestock products) |
| `source` | where the link comes from |

## `country_merges.yaml`

Areas merged into the country they belong to before any calculation: Hong Kong
and Macao into China (A2). Trade between them becomes domestic and drops out.

## `trade_items.yaml`

FAOSTAT trade items that are totals of other items, such as rice in milled
equivalent (item 30). They are dropped so nothing is counted twice (T16).

`non_food` lists crops and animal products that are not eaten (tobacco,
rubber, fibre crops, wool, silk, beeswax). They are dropped so dependency
covers food and feed only (T19).
