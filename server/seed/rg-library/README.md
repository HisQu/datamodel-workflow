# The RG library: the processes only RG's sources and data need

A library the RG project pins beside the DMW library ([ADR-0037](../../../docs/adr/0037-the-dmw-library-is-part-of-dmw.md)
D4). Its items left the DMW library on 27 Oct 2026, with new item IDs, because item IDs are
unique on a server; the DMW library's earlier versions keep the old ones.

| Items | What they are |
|---|---|
| `workflows/`, `steps/`, `tools/` | "Update the source" (M3-1): the reviewed `convert_rg_source` tool (body from `tools/rg/reviewed-tool.py`, import block sorted for the server's ruff), its step "Convert the source" over the Thread's bound `source_version`, proposing the corpus update for curator review; "Render the regests" (F11 option A, Johannes 27 Oct: "The regest tab may use daniels script however we like"; built provisionally): the reviewed tool `render_regests` runs Daniel's regest viewer (`HisQu/Ontology-Development`, `src/viewer/regest_viewer.py` at `4afd98e0`), pinned by SHA-256, never copied, staged from the project's hosted source "Ontology-Development", which RG's seed carries (the run binds it as its `source_version`; F84 D-15), on one entry: what was accepted on its document version (`accepted_instance_data@2`), its text, head and regests, and the model version's term cards; each statement is put on its fragment in Daniel's form (knowledge-data.md, "As built: one page per document"). Its `purpose` is `present_documents`: Documents shows the entry's newest `html_page` as RG's presentation of it, in DMW's design (F84 K-07, D-07, H-11) |
| `artifacts/rg-library-bindings.json` | Declares this project a library (`"module": "library"`); it binds no roles. The loader pins the DMW library in it (`seed.json`), as every project pins it (ADR-0037 D2) |

`just seed-rg` loads it as the project "RG library" before the RG project. Repin it from
`server/` with `uv run --no-sync python seed/rg-library/repin.py`.
