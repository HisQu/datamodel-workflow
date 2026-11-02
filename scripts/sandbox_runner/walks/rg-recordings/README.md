# Recording RG's example runs

A fresh `rg-texts` seed loads RG's text at RG_data `b5b325e` (A, `server/seed/rg/corpus/source.json`),
so that a curator can show the update to `9151318` (B). The campaign recorded its runs on B
([seed-compatibility.md](../../../../docs/demo/mvp3/seed-compatibility.md#c4-recordings-belong-to-b-not-a)),
and since the seed reads its pinned commit (`c6d3be36e`, 30 Oct) the importer refuses four of them.
Johannes, 2 Nov: "Re record fresh start".

Each walk here records one of them again, on A, with a real agent (Codex `gpt-6.1-sol`, the fleet
account's sign-in), with today's Workflow and items, and exports it into the job's
`saved-runs/` (scripts/sandbox_runner/README.md, "A walk with a real agent"):

| Walk | Saved run | What it records |
|---|---|---|
| `rg-03-modelling-rg3.json` | `03-modelling-rg3-10300058.json` | "Modelling mode: annotate and model" on RG 3 10300058, its annotations confirmed, its change set left open for review |
| `rg-04-modelling-rg5.json` | `04-modelling-rg5-10500240.json` | the same on RG 5 10500240 |
| `rg-07-extraction-rg8.json` | `07-extraction-rg8-10801796.json` | "Extraction mode: extract knowledge" on RG 8 10801796, reviewed and accepted |

```sh
just sandbox walk scripts/sandbox_runner/walks/rg-recordings/rg-03-modelling-rg3.json scripts/sandbox_runner/walks/rg-recordings/rg-07-extraction-rg8.json
just sandbox walk scripts/sandbox_runner/walks/rg-recordings/rg-04-modelling-rg5.json
```

A recording replaces its file in `server/seed/rg/rg-derived/saved-runs/` as it is: never edit a
recording's hashes, annotations or text. The modelling runs leave their change sets open, so a
fresh seed's data model doesn't change and no history file needs adding (built provisionally,
awaiting acceptance).
