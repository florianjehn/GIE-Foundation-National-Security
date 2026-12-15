# GIE Foundation National Security

Analysis model behind the GIE Foundation white paper *Food security is national
security: increasing resilience with plant protein*.

## How the model works

The flow from open data to the white paper and the web tool. Colors show the
build status of each module: **teal** built and tested, **pale teal** in
progress, **stone with dashed border** still to build, **white** data, config
and outputs.

```mermaid
flowchart TD
    subgraph SRC["Open data"]
        fao[("FAOSTAT<br/>FBS · QCL · TM · RFN · RP")]
        usda[("USDA ERS · NASS")]
        baci[("CEPII BACI<br/>bilateral trade")]
        risk[("WGI · UN voting · IFPRI")]
        lit[("Published studies<br/>emissions, prices, health,<br/>diets, yield response")]
    end

    subgraph SHARED["Shared code and config"]
        cfg[/"config/*.yaml<br/>parameters · scenarios · countries · HS codes"/]
        config["config.py<br/>paths, config loading, parameter checks"]
        plot_style["plot_style.py<br/>GIE chart style"]
    end

    subgraph PIPE["Model pipeline: src/, writes data/processed/"]
        run_all["run_all.py<br/>runs every module for one country"]
        download["download.py<br/>fetch raw data to data/raw/"]
        trade_network["trade_network.py<br/>trade matrix + re-export correction"]
        baseline["baseline.py<br/>what the country eats, produces, imports"]
        diet["diet.py<br/>scenario demand per food item"]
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
        site["site/<br/>static web tool"]
        paper[["White paper<br/>sections II–V"]]
    end

    fao & usda & baci & risk --> download
    lit --> cfg
    cfg --> config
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
    dependency & shocks & buffer & impacts --> grid

    grid --> site
    PIPE --> figures
    plot_style --> figures
    figures --> paper

    classDef built fill:#329190,color:#FFFFFF,stroke:#1F6463
    classDef progress fill:#A9D3D2,color:#000000,stroke:#329190
    classDef todo fill:#F4F4F3,color:#4F4F4F,stroke:#6B6B69,stroke-dasharray:4 3
    classDef data fill:#FFFFFF,color:#4F4F4F,stroke:#D6D6D3

    class fao,usda,baci,risk,lit,cfg,paper data
    class config,plot_style built
    class run_all,download,trade_network,baseline,diet,production,inputs,trade,dependency,shocks,buffer,impacts,grid,figures,site todo
```

The modules and steps are specified in `docs/repo_build_spec.md`.

## Installation

```bash
uv sync
uv run pytest
```

## Documentation

- `CLAUDE.md`: rules and conventions for this repo
- `docs/white_paper_outline.md`: the paper this model feeds
- `docs/repo_build_spec.md`: module and data specification
- `docs/style_guide.md`: GIE Foundation style for figures, web and text

## License

[Apache 2.0](LICENSE)
