# GIE Foundation National Security

Analysis model behind the GIE Foundation white paper *Food security is national
security: increasing resilience with plant protein*.

## How the analysis works

We ask one question: would the United States be less exposed to food and
farm-input shocks if more of its protein came from plants? The model answers it
in six steps, for any country (US first, then Germany and the EU).

1. **Baseline.** What the country eats, produces, imports and exports, from
   FAOSTAT food balances averaged over three recent years, including how much
   of each crop goes to animal feed. Foods are grouped into land-animal
   products, aquatic products, the protein-rich plant foods that make up the
   substitute mix (pulses, soybeans, groundnuts, tree nuts and seeds), and the
   rest (`config/fbs_groups.csv`). Maize and soybean use is checked against
   USDA supply and use tables.
2. **Diet scenarios.** Replace a share of animal protein, fish included
   (0–100 %), on a protein basis, with protein-rich plant foods grown
   domestically: pulses, soy foods, groundnuts, tree nuts and seeds. Every share
   runs with two mixes of these foods: the proportions the country eats today
   (with soy protein that FAOSTAT misses added) and the EAT-Lancet proportions.
   Tree nuts and peanuts may grow only up to their largest harvested area on
   record; protein above that comes from the other foods in the mix.
   Guideline diets (EAT-Lancet, the US healthy vegetarian
   pattern) and concrete policy levers (school meals, federal purchasing) are
   named scenarios on the same scale. All scenarios are defined in plain CSV
   files in `config/scenarios/` that anyone can edit.
3. **Production and inputs.** Livestock production and imports fall with
   demand, in proportion to their current shares; exports stay. Feed falls by
   the same protein-weighted share as livestock production. Less feed frees
   cropland: feed crops at their domestic yield, oilseed meal through its share
   of the value of the crushed oilseed, and hay land with fewer cattle and
   sheep. Grazing land is freed too but is not used for crops. The substitutes
   grow on the freed cropland at domestic yields; what is left over leaves
   production. A switch also stops all livestock exports, so production falls
   further. From
   the new crop and livestock mix we compute the fertilizer (N, P, K and the
   natural gas behind N), pesticides and energy the food system needs.
4. **Trade and dependency.** Imports of food and inputs by partner country,
   corrected for re-exports so they point to the country that actually
   produced them. Processed foods are traced one step further, to the
   countries where their crops were grown: Mexican beer brewed from Australian
   barley counts partly as Australian. A commodity tree in
   `config/commodity_tree.csv` says which crop each product is made from. We then measure how dependent the country is: import share,
   how concentrated the suppliers are, and how risky they are (political
   stability from the World Bank governance indicators, plus distance from the
   home country in UN General Assembly voting).
5. **Stress tests.** Three shocks, each run for the current diet and every
   scenario: fertilizer exports from Russia, Belarus and China stop, natural gas
   prices spike, and Brazil stops exporting soy. We report the calories,
   protein and cost at risk. We also test the main counterargument, that
   livestock is a buffer because feed grain can be eaten in a crisis: how big
   that buffer is, how fast it can be used, and what it costs compared with
   grain reserves.
6. **Impacts.** For each scenario: import bill, food spending, healthcare
   costs, emissions and climate damages, and health effects scaled from
   published studies.

The results feed the white paper's figures, one notebook per named scenario
that explores it in detail, and a static web tool where readers can move the
diet slider themselves. The web tool is built step by step as the model
grows: it shows the diet, livestock and land results now, with a slider for
the share replaced, a switch between the two substitute mixes and a switch
that stops livestock exports. Run `uv run python src/grid.py USA`, then
`uv run python -m http.server -d docs` and open http://localhost:8000.
Every number the model uses sits in
`config/parameters.yaml` with its unit and source.

## Flow chart

From open data to the white paper and the web tool. Colors show the build
status of each module: **teal** built and tested, **pale teal** in
progress, **stone with dashed border** still to build, **white** data, config
and outputs.

```mermaid
flowchart TD
    subgraph SRC["Open data"]
        fao[("FAOSTAT<br/>FBS · QCL · SCL · TM · RL · RFN · RP")]
        usda[("USDA ERS · NASS · FAS PSD")]
        baci[("CEPII BACI<br/>bilateral trade")]
        risk[("WGI · UN voting · IFPRI")]
        ne[("Natural Earth<br/>country shapes")]
        lit[("Published studies<br/>emissions, prices, health,<br/>diets, yield response,<br/>FAO conversion factors")]
    end

    subgraph SHARED["Shared code and config"]
        cfg[/"config/*.yaml<br/>parameters · countries · HS codes · sources"/]
        scen[/"config/scenarios/*.csv<br/>named scenarios · policy levers ·<br/>guideline diets · slider shares"/]
        tree_csv[/"config/commodity_tree.csv<br/>which crop each product is made from"/]
        config["config.py<br/>paths, config loading, parameter checks"]
        plot_style["plot_style.py<br/>GIE chart style"]
        scenarios["scenarios.py<br/>load and check scenario CSVs"]
        commodity_tree["commodity_tree.py<br/>load and check the commodity tree"]
    end

    subgraph PIPE["Model pipeline: src/, writes data/processed/"]
        run_all["run_all.py<br/>runs every module for one country"]
        download["download.py<br/>fetch raw data to data/raw/"]
        trade_network["trade_network.py<br/>trade matrix + re-export correction<br/>+ farm origin of processed food"]
        baseline["baseline.py<br/>what the country eats, produces, imports<br/>+ food groups, checked against USDA"]
        diet["diet.py<br/>scenario demand per food item<br/>(share sweep built; guideline diets, levers: step 6)"]
        production["production.py<br/>livestock, feed, freed land, substitutes"]
        inputs["inputs.py<br/>N, P, K, gas, pesticides, energy"]
        trade["trade.py<br/>imports by partner country"]
        dependency["dependency.py<br/>IDR, HHI, risk-weighted imports"]
        shocks["shocks.py<br/>fertilizer cutoff, gas spike, Brazil soy"]
        buffer["buffer.py<br/>meat buffer: size, speed, cost"]
        impacts["impacts.py<br/>money, emissions, health"]
        grid["grid.py<br/>precomputed scenario grid"]
    end

    subgraph OUT["Outputs"]
        figures["figures.py<br/>one function per paper figure"]
        notebooks["notebooks.py<br/>one notebook per named scenario<br/>+ slider sweep, from a template"]
        site["docs/<br/>static web tool"]
        paper[["White paper<br/>sections II–V"]]
    end

    fao & usda & baci & risk & ne --> download
    lit --> cfg
    cfg --> config
    scen --> scenarios
    lit --> tree_csv
    tree_csv --> commodity_tree
    commodity_tree --> trade_network
    scenarios --> diet
    scenarios --> grid
    config --> PIPE
    run_all -.-> download

    download --> trade_network
    download --> baseline
    baseline --> diet
    diet --> production
    production --> inputs
    production --> trade
    inputs --> trade
    trade_network --> trade
    trade --> dependency
    production --> shocks
    inputs --> shocks
    dependency --> shocks
    trade_network -->|Brazil soy| shocks
    baseline --> buffer
    production --> impacts
    trade --> impacts
    diet -->|health| impacts
    diet & production --> grid
    dependency & shocks & buffer & impacts --> grid

    grid --> site
    PIPE --> figures
    plot_style --> figures
    PIPE --> notebooks
    plot_style --> notebooks
    figures --> paper

    classDef built fill:#329190,color:#FFFFFF,stroke:#1F6463
    classDef progress fill:#A9D3D2,color:#000000,stroke:#329190
    classDef todo fill:#F4F4F3,color:#4F4F4F,stroke:#6B6B69,stroke-dasharray:4 3
    classDef data fill:#FFFFFF,color:#4F4F4F,stroke:#D6D6D3

    class fao,usda,baci,risk,ne,lit,cfg,scen,tree_csv,paper data
    class config,plot_style,download,scenarios,commodity_tree,trade_network,baseline built
    class diet progress
    class production built
    class grid,site progress
    class run_all,inputs,trade,dependency,shocks,buffer,impacts,figures,notebooks todo
```

The modules and steps are specified in `context/repo_build_spec.md`.

## Installation

```bash
uv sync
uv run pytest
```

## Documentation

- `CLAUDE.md`: rules and conventions for this repo
- `context/model_assumptions.md`: every significant assumption the model makes, and why
- `context/white_paper_outline.md`: the paper this model feeds
- `context/repo_build_spec.md`: module and data specification
- `context/style_guide.md`: GIE Foundation style for figures, web and text

## License

[Apache 2.0](LICENSE)
