# codemap

Tools that read a .NET codebase and draw what is in it: the groups the build enforces, the layers inside them,
what crosses each edge, and how calls travel. The map describes. It does not recommend.

Facts come from instruments (the compiler, the EF model, the SQL parser, the project files). A model names
nothing and decides nothing here. Every step gives the same output on every run.

Built against `jeffspoolspa/jpsinternal`; that repository's map is kept under `map/` as the worked example.
.NET only for now.

## What is where

| Path | What |
|---|---|
| `tools/mapper` | Extractor 1: persisted types, from EF Core's own model |
| `tools/mapper.links` | Extractor 2: which methods convert between a row type and a domain type |
| `tools/mapper.logic` | Extractor 3: every statement that is business logic |
| `tools/mapper.graph` | Extractor 5: every project, layer, class and member, and every call between them |
| `tools/mapper.model` | Python steps that merge the facts and derive from them (one fact file each) |
| `tools/mapper.views` | The pictures. `system_view.py` is the current one |
| `skills/codemap` | The skill's instructions and encoding notes |
| `map/decisions.yaml` | Every decision, with the reason and the facts behind it (d001 to d047) |
| `map/research/visual-language.md` | The principles of the picture |
| `map/view/system.html` | The picture of jpsinternal: the whole codebase, each group opened, each pair of groups |
| `map/model/*.yaml` | Hand-checked inputs: wire labels and earlier labelling |

Generated facts (`map/facts`, `map/derived`, `map/model/*.jsonl`) are not kept here. They are rebuilt.

## Running it

Run every command from the root of the codebase being mapped. `CODEMAP` is the path to this repository.
The tools write into `map/` under the current folder.

    export CODEMAP=/path/to/codemap
    # extractors (need the .NET SDK the codebase builds with; about a minute each)
    dotnet run --project $CODEMAP/tools/mapper       -- .
    dotnet run --project $CODEMAP/tools/mapper.links -- . src/Host/Host.csproj
    dotnet run --project $CODEMAP/tools/mapper.logic -- . src/Host/Host.csproj
    dotnet run --project $CODEMAP/tools/mapper.graph -- . src/Host/Host.csproj
    # facts derived from them (python 3 with pglast), in this order
    for s in projects_facts build kinds factory_facts context_facts layers wiring_facts traffic_facts work_facts; do
      python3 $CODEMAP/tools/mapper.model/$s.py
    done
    # the picture
    python3 $CODEMAP/tools/mapper.views/system_view.py        # -> map/view/system.html

`src/Host/Host.csproj` is the project that builds the runnable program. `projects_facts.py` finds it from the
project files; the extractors still take it as an argument.

Checks: `python3 $CODEMAP/tools/mapper.model/label_check.py` (labels against signatures).
`system_view.py` stops if the parts do not add up to the whole.

## State (2026-12-13)

- The whole-codebase picture, one group opened, and each pair of groups are generated and linked in one page.
- The jpsinternal facts in `map/view` were extracted at commit 4cf614d. Re-run before relying on them.
- Open items are listed under `open:` in the last entries of `map/decisions.yaml`.
- Older pieces (`board.js`, `plant.js`, `factory.js`, `gen_view.py`, `skills/codemap/encoding.yaml`) belong to a
  first design that was dropped. They are kept for history and are not used by `system_view.py`.
