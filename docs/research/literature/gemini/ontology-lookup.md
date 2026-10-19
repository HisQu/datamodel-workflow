# Ontology lookup: supplementary citation and claim audit

Checked **2026-10-19**, beginning 11:09 UTC / 13:09 Europe/Berlin (UTC+02:00). The clock was read from the UTC time tool. The capture and local design documents use the label **2026-10-20**. That label does not establish future verification. A project scheduled for 2027 is described as planned.

Assigned secondary report: [Agentic Ontology Lookup for Large Language Models](../../2026-10-20-gemini/agentic-ontology-lookup.md), captured 2026-10-19 from the public share. Previous audit: [Knowledge graph agents and ontology retrieval](../kg-agents-and-ontology-retrieval.md), all LIT-001–026 and CL-ONTO-001–047 read. This is a supplementary audit of the new report’s claims. It does not replace the original audit or change a specification.

The strongest useful evidence supports bounded identifier discovery, exact ontology reads and separate formal checks. The report overstates several causal and performance conclusions. Its main cost targets remain untested. Important corrections concern RIGOR revisions, incorrect numerical attributions, reasoning completeness, matching cardinality and SHACL target coverage.

## Sources and citation coverage

### Counting and evidence rules

A source entry is one identified document, implementation, explicit related official-page cluster, or numbered unresolved source. Revisions with material differences get separate entries. Reused source IDs retain their earlier identities. A working page establishes reachability; it does not establish a technical claim. Public author-upload copies are identified as such. No private records, secrets or server database were accessed. PDFs were parsed in memory; none were saved.

Each claim has exactly one verdict: **yes**, **partly**, **no**, or **not verifiable**. “Yes” normally means the source reports the finding, not independent replication. “No” includes a contradicted attribution or semantic inference, not an accusation that a source was fabricated. Source-bundle verdicts summarize the attributed claims and are counted separately. Recommendations are advice and are not additional empirical claim units.

- **88 source entries:** **75 new records, LIT-180–254**, and **13 reused records**: LIT-001, 002, 003, 004, 015, 016, 022, 023, 024, 025, 026, 043 and 066. **84/88 identities** have a readable confirming URL; **4/88** remain provisional or lack a usable confirming primary source. Source-bundle verdicts: **yes 4; partly 71; no 4; not verifiable 9**. Sum: 88.
- **103 claim units**, GEM-CL-ONTO-001–103: **yes 21; partly 35; no 27; not verifiable 20**. Sum: 103. These exhaust the explicit units in this audit, including quantitative proposals. Repeated report sentences are not counted again.
- **70/70 numbered citation IDs** have a supplied-URL check and an attribution verdict below. They map to **56 source records** after explicit identity/revision resolution.
- The body contains **43 distinct URLs**: 39 already in the citation map, two additional substantive repository links, and two rendering placeholders. Thus **72/72 substantive citation/body URLs were attempted**. **64/72** exposed readable material through at least one fetch path; **8/72** did not: citation IDs **1, 11, 29, 47, 53, 59, 61 and 62**. Several inaccessible cited routes were resolved through readable primary alternatives. “Readable” includes abstracts, directories and mirrors and must not be mistaken for full primary evidence.
- The capture appendix has **373 distinct raw URLs**. Removing fragments yields **303 resource URLs**: **163 non-favicon resources** representing 233 raw URLs, and **140 favicon URLs**. The 70 fragment aliases do not constitute 70 new studies. The inventory below accounts for all 373 raw entries. Unnumbered discovery links and visual assets are not promoted into report citations.
- **28 recommendations**, GEM-REC-ONTO-01–28. Unused reserved new IDs: LIT-255–279.

### Citation coverage table

All rows were checked on 2026-10-19. The primary-source column names a resolved source or a corrective primary reference. It does not imply the supplied secondary page proved the claim. The source record and claim ledger give the exact attribution and limitations.

| Citation ID | Supplied URL | Primary/canonical resolution and source ID | Open/check outcome | Claim-bundle support |
|---|---|---|---|---|
| 1 | [supplied](https://openreview.net/pdf?id=7MVoH9Y3mi) | [LIT-180](https://openreview.net/pdf?id=7MVoH9Y3mi) | Blocked: verification/403; no full text. Provisional identity only. | not verifiable |
| 2 | [supplied](https://aclanthology.org/2025.acl-long.468.pdf) | [LIT-181](https://aclanthology.org/2025.acl-long.468.pdf) | Publisher PDF read; primary method/results. | partly |
| 3 | [supplied](https://arxiv.org/html/2605.09184v1) | [LIT-182](https://arxiv.org/html/2605.09184v1) | Exact v1 full HTML read; limitations checked. | partly |
| 4 | [supplied](https://jshun.csail.mit.edu/Reknos.pdf) | [LIT-249](https://jshun.csail.mit.edu/Reknos.pdf) | PDF read; it is ReKnoS, not StructGPT. | no |
| 5 | [supplied](https://arxiv.org/html/2407.10805v1) | [LIT-253](https://arxiv.org/html/2407.10805v1) | Exact v1 HTML read; separate from later v7. | partly |
| 6 | [supplied](https://arxiv.org/pdf/2605.09184) | [LIT-182](https://arxiv.org/html/2605.09184v1) | PDF read; same preprint as citation 3. | partly |
| 7 | [supplied](https://arxiv.org/abs/2512.05594) | [LIT-183](https://arxiv.org/html/2512.05594v1) | Abstract and original full v1 HTML read. | partly |
| 8 | [supplied](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) | [LIT-066](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) | Exact 2026 revision read; names/results sections. | partly |
| 9 | [supplied](https://50587616.fs1.hubspotusercontent-na1.net/hubfs/50587616/Sales%20Collateral/career-highways-sign-whitepaper.pdf) | [LIT-184](https://50587616.fs1.hubspotusercontent-na1.net/hubfs/50587616/Sales%20Collateral/career-highways-sign-whitepaper.pdf) | PDF read; vendor measurements only. | partly |
| 10 | [supplied](https://cris.uni-muenster.de/portal/de/project/198014724) | [LIT-185](https://cris.uni-muenster.de/portal/de/project/198014724) | Official project page read; project starts in 2027. | no |
| 11 | [supplied](https://lobehub.com/mcp/fabio-rovai-open-ontologies) | [LIT-228](https://github.com/fabio-rovai/open-ontologies); supplied item LIT-186 | Web error; direct 200 application shell only. No usable text. | not verifiable |
| 12 | [supplied](https://news.ycombinator.com/item?id=47356390) | [LIT-182](https://arxiv.org/html/2605.09184v1); supplied item LIT-187 | Public post read; developer promotion. | partly |
| 13 | [supplied](https://developer.cloud.tencent.com/article/2740310) | [LIT-236 / LIT-237](https://github.com/oxigraph/oxigraph); supplied item LIT-188 | Secondary Chinese overview read; technical claims checked elsewhere. | partly |
| 14 | [supplied](https://www.knowledgegraphnavigator.com/languages/shacl/) | [LIT-016](https://www.w3.org/TR/shacl/); supplied item LIT-189 | Secondary guide read; normative SHACL checked separately. | partly |
| 15 | [supplied](https://arxiv.org/abs/2605.09184) | [LIT-182](https://arxiv.org/html/2605.09184v1) | Primary abstract read; matches LIT-182. | partly |
| 16 | [supplied](https://github.com/fabio-rovai/open-ontologies) | [LIT-228](https://github.com/fabio-rovai/open-ontologies) | Official README read; current build differs from paper-era counts. | partly |
| 17 | [supplied](https://arxiv.org/html/2407.11417v2) | [LIT-190](https://arxiv.org/html/2407.11417v2) | Exact v2 full HTML read. | partly |
| 18 | [supplied](https://aclanthology.org/2024.findings-emnlp.938.pdf) | [LIT-190](https://arxiv.org/html/2407.11417v2) | Publisher PDF read; same study as citation 17. | partly |
| 19 | [supplied](https://arxiv.org/abs/2407.11417) | [LIT-190](https://arxiv.org/html/2407.11417v2) | Primary abstract read. | partly |
| 20 | [supplied](https://aclanthology.org/2024.findings-emnlp.938/) | [LIT-190](https://arxiv.org/html/2407.11417v2) | Publisher identity and PDF read. | partly |
| 21 | [supplied](https://www.researchgate.net/publication/415568339_SPARQL-LLM_in_the_TEXT2SPARQL_2026_Challenge) | [LIT-192](https://arxiv.org/html/2610.13648v1); supplied item LIT-192 | Web tool exposed publication text; direct HTTP 403. Original at citation 24 read. | partly |
| 22 | [supplied](https://github.com/AKSW/ARUQULA) | [LIT-191](https://arxiv.org/abs/2510.02200) | Official README read; ranks are for 2025. | partly |
| 23 | [supplied](https://arxiv.org/abs/2510.02200) | [LIT-191](https://arxiv.org/abs/2510.02200) | Primary abstract/citation read; implementation supports ranks. | partly |
| 24 | [supplied](https://arxiv.org/html/2610.13648v1) | [LIT-192](https://arxiv.org/html/2610.13648v1) | Exact v1 HTML read, method and result tables. | partly |
| 25 | [supplied](https://arxiv.org/abs/2307.07697) | [LIT-001](https://arxiv.org/abs/2307.07697) | Primary abstract reopened; exact source identity reused. | partly |
| 26 | [supplied](https://arxiv.org/abs/2407.10805) | [LIT-004](https://arxiv.org/abs/2407.10805) | Primary abstract reopened; later title/revision distinguished from citation 5. | partly |
| 27 | [supplied](https://www.alphaxiv.org/abs/2407.10805) | [LIT-004](https://arxiv.org/abs/2407.10805); supplied item LIT-004 | Web error; direct alphaXiv summary readable. Primary source at citation 26. | partly |
| 28 | [supplied](https://arxiv.org/html/2501.14300v1) | [LIT-193](https://arxiv.org/html/2501.14300v1) | Exact v1 method and tables read. | partly |
| 29 | [supplied](https://openprairie.sdstate.edu/cgi/viewcontent.cgi?article=2874&context=etd2) | [LIT-194](https://openprairie.sdstate.edu/etd2/1863/) | 403/full thesis unavailable; institutional abstract at /etd2/1863/ read. | partly |
| 30 | [supplied](https://github.com/dosonleung/FastToG) | [LIT-193](https://arxiv.org/html/2501.14300v1) | Redirect to sherlockl01/FastToG; official README read. | partly |
| 31 | [supplied](https://arxiv.org/abs/2501.14300) | [LIT-193](https://arxiv.org/html/2501.14300v1) | Primary abstract read; LIT-193 paper. | partly |
| 32 | [supplied](https://arxiv.org/abs/2402.11163) | [LIT-181](https://aclanthology.org/2025.acl-long.468.pdf) | Primary abstract read; publisher PDF at citation 2. | partly |
| 33 | [supplied](https://github.com/sbl-sdsc/mcp-proto-okn) | [LIT-195](https://github.com/sbl-sdsc/mcp-proto-okn) | Official README expansion/troubleshooting sections read. | partly |
| 34 | [supplied](https://github.com/ThHanke/ontosphere) | [LIT-196](https://github.com/ThHanke/ontosphere) | Official README reasoning/repair and benchmark caveats read. | partly |
| 35 | [supplied](https://arxiv.org/html/2506.01232v1) | [LIT-197](https://arxiv.org/html/2506.01232v1) | Exact v1 HTML read; MPNet retrieval. | partly |
| 36 | [supplied](https://arxiv.org/pdf/2506.01232) | [LIT-252](https://arxiv.org/pdf/2506.01232v2) | PDF read; resolves to v2 (2026-07-26), MiniLM/k=3; separate record. | partly |
| 37 | [supplied](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf) | [LIT-198](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf) | PDF read; repair policies and failures checked. | partly |
| 38 | [supplied](https://proceedings.neurips.cc/paper_files/paper/2025/file/b33ad9d46ab2a23b6783d954121d26e3-Paper-Conference.pdf) | [LIT-199](https://proceedings.neurips.cc/paper_files/paper/2025/file/b33ad9d46ab2a23b6783d954121d26e3-Paper-Conference.pdf) | PDF read; separate DP framework. | partly |
| 39 | [supplied](https://www.alphaxiv.org/@zhaoquan-gu) | [LIT-193](https://arxiv.org/html/2501.14300v1); supplied item LIT-200 | Public scholarly listing read; no experiment evidence. | not verifiable |
| 40 | [supplied](https://skillsllm.com/skill/open-ontologies) | [LIT-228](https://github.com/fabio-rovai/open-ontologies); supplied item LIT-201 | Directory read; canonical implementation at citation 16. | partly |
| 41 | [supplied](https://arxiv.org/pdf/2307.06917) | [LIT-202](https://arxiv.org/pdf/2307.06917) | Original PDF read, Mondial Tables 2–3. | partly |
| 42 | [supplied](https://www.researchgate.net/publication/379840548_LLM-assisted_Knowledge_Graph_Engineering_Experiments_with_ChatGPT) | [LIT-202](https://arxiv.org/pdf/2307.06917); supplied item LIT-202 | Web tool exposed author-upload text; direct 403. Original at citation 41 read. | partly |
| 43 | [supplied](https://github.com/ekzhu/mcp-server-sparql) | [LIT-203](https://github.com/ekzhu/mcp-server-sparql) | Official README read; single query primitive. | partly |
| 44 | [supplied](https://github.com/rareba/sparql-mcp) | [LIT-204](https://github.com/rareba/sparql-mcp) | Official README read; includes introspection, contrary to report. | no |
| 45 | [supplied](https://www.reddit.com/r/mcp/comments/1ooqeqy/mcp_tool_descriptions_best_practices/) | [LIT-066](https://modelcontextprotocol.io/specification/2026-07-28/server/tools); supplied item LIT-205 | Forum readable in web tool; direct shell only. No controlled technical evidence. | not verifiable |
| 46 | [supplied](https://arxiv.org/html/2507.08432v1) | [LIT-206](https://arxiv.org/html/2507.08432v1) | Exact v1 full HTML read; explanation architecture. | partly |
| 47 | [supplied](https://www.mdpi.com/2076-3417/16/4/1821) | [LIT-207](https://api.crossref.org/works/10.3390/app16041821) | Publisher blocked (403/429), PDF/XML also blocked; Crossref metadata and official repo read. | not verifiable |
| 48 | [supplied](https://keet.wordpress.com/page/2/) | [LIT-015](https://www.w3.org/TR/owl2-manchester-syntax/); supplied item LIT-208 | Rolling blog archive read; intended specific passage not resolved. | not verifiable |
| 49 | [supplied](https://raw.githubusercontent.com/mlresearch/v284/main/assets/barua25a/barua25a.pdf) | [LIT-209](https://proceedings.mlr.press/v284/barua25a.html) | Web parser rejected octet-stream; exact PDF retrieved/parsed in memory. | partly |
| 50 | [supplied](https://ceur-ws.org/Vol-3739/abstract-18.pdf) | [LIT-210](https://ceur-ws.org/Vol-3739/abstract-18.pdf) | Full five-page PDF read. | partly |
| 51 | [supplied](https://arxiv.org/html/2511.05991v1) | [LIT-211](https://arxiv.org/html/2511.05991v1) | Exact v1 HTML and primary abstract read. | partly |
| 52 | [supplied](https://www.researchgate.net/publication/382866036_NeOn-GPT_A_Large_Language_Model-Powered_Pipeline_for_Ontology_Learning) | [LIT-212](https://2025.eswc-conferences.org/wp-content/uploads/2024/05/77770034.pdf) | Author-upload text read via web tool; original conference PDF also read. | partly |
| 53 | [supplied](https://daily.dev/posts/defining-mcp-tools-in-c-attributes-json-schema-and-error-handling-a9g2dlmba) | [LIT-066](https://modelcontextprotocol.io/specification/2026-07-28/server/tools); supplied item LIT-213 | 200, empty article body. Original article unresolved. | not verifiable |
| 54 | [supplied](https://arxiv.org/pdf/2607.17963) | [LIT-214](https://arxiv.org/pdf/2607.17963) | Original PDF read; ontology retrieval and human review. | partly |
| 55 | [supplied](https://www.biorxiv.org/content/10.64898/2026.05.29.728869v2.full.pdf) | [LIT-215](https://www.biorxiv.org/content/10.64898/2026.05.29.728869v2.full.pdf) | Web error; exact v2 PDF successfully retrieved/parsed in memory. | partly |
| 56 | [supplied](https://www.scribd.com/document/1059801206/Comparative-Analysis-of-Open-Source-Knowledge-Graph-Systems-for-Military-Reconnaissance) | [LIT-245](https://owlready2.readthedocs.io/en/latest/onto.html); supplied item LIT-216 | Web exposed mirror body; primary publisher/author metadata unresolved. | not verifiable |
| 57 | [supplied](https://cris.unibo.it/bitstream/11585/1031712/1/2025-actively-learning-el-terminologies-from-llms.pdf) | [LIT-217](https://journals.sagepub.com/doi/10.3233/FAIA251009) | Initial web PDF open succeeded; later 403. Publisher full text and institutional metadata read. | partly |
| 58 | [supplied](https://ceur-ws.org/Vol-4230/dl-paper5.pdf) | [LIT-218](https://ceur-ws.org/Vol-4230/dl-paper5.pdf) | Web error; exact PDF retrieved/parsed in memory; CEUR contents confirmed. | partly |
| 59 | [supplied](https://openreview.net/forum?id=ebVC7S5VMF) | [LIT-209](https://proceedings.mlr.press/v284/barua25a.html); supplied item LIT-209 | Forum challenged; publisher record and exact official PDF resolve same paper. | partly |
| 60 | [supplied](https://www.alphaxiv.org/abs/2608.09028) | [LIT-219](https://arxiv.org/html/2608.09028v1); supplied item LIT-219 | alphaXiv summary read; original arXiv v1 read independently. | partly |
| 61 | [supplied](https://pmc.ncbi.nlm.nih.gov/articles/PMC12490122/) | [LIT-220](https://arxiv.org/pdf/2505.18470); supplied item LIT-220 | PMC challenge; original arXiv PDF/method and author-deposited journal PDF resolved. | partly |
| 62 | [supplied](https://corescholar.libraries.wright.edu/cgi/viewcontent.cgi?article=4180&context=etd_all) | [LIT-221](https://corescholar.libraries.wright.edu/etd_all/3039/) | 403 PDF; institutional title/abstract read; full evidence unavailable. | not verifiable |
| 63 | [supplied](https://aclanthology.org/2026.lt4hala-1.14.pdf) | [LIT-222](https://aclanthology.org/2026.lt4hala-1.14.pdf) | Publisher PDF read, methods and error analysis. | partly |
| 64 | [supplied](https://github.com/bio-ontology-research-group/aberowl2) | [LIT-223](https://github.com/bio-ontology-research-group/aberowl2) | Official repository evaluation table read. | partly |
| 65 | [supplied](https://www.facebook.com/connecteddata/posts/open-ontologiesplan-a-change-to-a-production-ontology-see-every-consequence-befo/1575455027960192/) | [LIT-228](https://github.com/fabio-rovai/open-ontologies); supplied item LIT-250 | Web error; direct public retrieval returned post text, including parity claim. | partly |
| 66 | [supplied](https://arxiv.org/html/2512.05594v1) | [LIT-183](https://arxiv.org/html/2512.05594v1) | Exact original v1 full HTML read. | partly |
| 67 | [supplied](https://d-nb.info/1382528000/34) | [LIT-224](https://d-nb.info/1382528000/34) | Overview PDF read; task definitions/results. | partly |
| 68 | [supplied](https://www.smarason.is/en/blogg/building-institutional-knowledge-graph-neo4j) | [LIT-225](https://www.smarason.is/en/blogg/building-institutional-knowledge-graph-neo4j) | Web-rendered author article read; direct page had empty body. | partly |
| 69 | [supplied](https://arxiv.org/pdf/2404.17524) | [LIT-226](https://arxiv.org/pdf/2404.17524) | Original PDF read; check methodology. | partly |
| 70 | [supplied](https://www.cambridge.org/core/journals/knowledge-engineering-review/article/automating-agentic-collaborative-ontology-engineering-with-roleplaying-simulation-of-llmpowered-agents-and-rag-technology/C4DFC9BD18020226B4CC763BE7056659) | [LIT-227](https://www.cambridge.org/core/journals/knowledge-engineering-review/article/automating-agentic-collaborative-ontology-engineering-with-roleplaying-simulation-of-llmpowered-agents-and-rag-technology/C4DFC9BD18020226B4CC763BE7056659) | Publisher full article read; no support found for the named telemetry attribution. | partly |

Additional substantive links in the report body:

| Direct body URL | Source record | Checked evidence | Support |
|---|---|---|---|
| [SIB SPARQL-LLM](https://github.com/sib-swiss/sparql-llm) | LIT-192 official cluster | README opened; paper’s approach checked independently | partly |
| [LLMs4OL](https://github.com/HamedBabaei/LLMs4OL) | LIT-254 | README opened; separate from the 2025 overview LIT-224 | yes for project/task identity |

### Source records

Every record has an English summary. Its listed claim IDs identify the report attributions being audited. All check dates are actual dates. Primary sources carry technical conclusions; secondary directories, posts and mirrors are retained for citation traceability.

### LIT-001 — Reused Think-on-Graph identity

**Citation:** Reuse LIT-001 in ../kg-agents-and-ontology-retrieval.md: Jiashuo Sun, Chengjin Xu, Lumingyuan Tang, Saizhuo Wang, Chen Lin, Yeyun Gong, Lionel M. Ni, Heung-Yeung Shum and Jian Guo. Think-on-Graph. ICLR 2024; arXiv:2307.07697, v6 2024-03-24.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/abs/2307.07697). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The identity is unchanged. Gemini’s new field-wide claims exceed a study of iterative KGQA. Reported best results on six of nine benchmarks do not demonstrate that all vector retrieval fails on formal constraints.

**Evidence read:** Primary identity reopened; original audit’s full method/results already read. **Report claims:** [GEM-CL-ONTO-090](#gem-cl-onto-090).

### LIT-002 — Reused StructGPT identity

**Citation:** Reuse LIT-002: Jinhao Jiang, Kun Zhou, Zican Dong, Keming Ye, Wayne Xin Zhao and Ji-Rong Wen. StructGPT: A General Framework for Large Language Model to Reason over Structured Data. EMNLP 2023; arXiv v2, 2023-10-23.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/abs/2305.09645). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

StructGPT already uses iterative reading and reasoning through specialized interfaces. It is not simply a static ontology-subgraph preload. Its fixed interaction design is a narrower distinction than the report’s historical dichotomy.

**Evidence read:** Primary abstract reopened; original audit’s full-text method/results read. **Report claims:** [GEM-CL-ONTO-001](#gem-cl-onto-001), [GEM-CL-ONTO-049](#gem-cl-onto-049).

### LIT-003 — Reused Reasoning on Graphs identity

**Citation:** Reuse LIT-003: Linhao Luo, Yuan-Fang Li, Gholamreza Haffari and Shirui Pan. Reasoning on Graphs: Faithful and Interpretable Large Language Model Reasoning. ICLR 2024; arXiv v2, 2024-02-24.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/abs/2310.01061). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

RoG plans paths, retrieves valid graph paths and reasons over them. It includes training. The report’s fixed-workflow comparison is plausible but does not establish a universal generational replacement or training-free DMW benefit.

**Evidence read:** Primary abstract reopened; original audit’s full method read. **Report claims:** [GEM-CL-ONTO-001](#gem-cl-onto-001).

### LIT-004 — Reused Think-on-Graph 2.0 identity

**Citation:** Reuse LIT-004: Shengjie Ma, Chengjin Xu, Xuhui Jiang, Muzhi Li, Huaren Qu, Cehao Yang, Jiaxin Mao and Jian Guo. Think-on-Graph 2.0. ICLR 2025; arXiv:2407.10805. Report cites v1 (2024-07-15), with an earlier title, as well as the latest abstract; original audit pins v7 (2025-02-10).

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/abs/2407.10805). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

This is the same evolving work, not a new source identity. It couples graph and text retrieval. That hybrid is materially different from rejecting retrieval or proving all graph constraints should be handled through seven fixed tools.

**Evidence read:** Exact cited v1 HTML and abstract opened; alphaXiv failed in web tool but direct route returned its summary. **Report claims:** [GEM-CL-ONTO-090](#gem-cl-onto-090).

### LIT-015 — Reused Manchester standard

**Citation:** Reuse LIT-015: Matthew Horridge and Peter F. Patel-Schneider, editors. OWL 2 Manchester Syntax (Second Edition). W3C Working Group Note, 2012-12-11.

**Identity:** verified. **Confirming URL:** [opened source](https://www.w3.org/TR/owl2-manchester-syntax/). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

Manchester is a readable OWL syntax with defined grammar. This supports rendering class expressions. The Note is not a comparative LLM benchmark and does not establish lossless coverage for every RDF graph.

**Evidence read:** Official syntax definition reopened. **Report claims:** [GEM-CL-ONTO-060](#gem-cl-onto-060).

### LIT-016 — Reused SHACL normative cluster

**Citation:** Reuse LIT-016: Holger Knublauch and Dimitris Kontokostas, editors. Shapes Constraint Language (SHACL). W3C Recommendation, 2017-07-20. Original audit also records SHACL 1.2 Core draft, 2026-10-14.

**Identity:** verified. **Confirming URL:** [opened source](https://www.w3.org/TR/shacl/). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

Conformance concerns the selected focus nodes and constraints. Empty targets can pass without checking the intended annotations. SHACL conformance is neither vocabulary completeness nor OWL consistency. Extra identifier and target-coverage checks need explicit contracts.

**Evidence read:** 2017 normative target, class, count and validation-report definitions reopened. Draft status comes from existing audit, not a new implementation assertion. **Report claims:** [GEM-CL-ONTO-024](#gem-cl-onto-024), [GEM-CL-ONTO-025](#gem-cl-onto-025), [GEM-CL-ONTO-026](#gem-cl-onto-026), [GEM-CL-ONTO-082](#gem-cl-onto-082).

### LIT-022 — Reused Sentence-BERT / local encoding cluster

**Citation:** Reuse LIT-022: Nils Reimers and Iryna Gurevych. Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks. EMNLP-IJCNLP 2019, ACL, pp. 3982–3992, November 2019. Official Sentence Transformers usage documentation, undated, retrieved 2026-10-19.

**Identity:** verified. **Confirming URL:** [opened source](https://aclanthology.org/D19-1410/). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

Sentence encoders support reusable local text vectors. This is a methodological basis for retaining v1’s flow. It does not establish a particular historical-language score or sub-8-ms CPU latency.

**Evidence read:** Publisher abstract and https://sbert.net/docs/sentence_transformer/usage/usage.html reopened. **Report claims:** [GEM-CL-ONTO-084](#gem-cl-onto-084), [GEM-CL-ONTO-086](#gem-cl-onto-086), [GEM-CL-ONTO-101](#gem-cl-onto-101).

### LIT-023 — Reused BM25 identity

**Citation:** Reuse LIT-023: Stephen Robertson and Hugo Zaragoza. The Probabilistic Relevance Framework: BM25 and Beyond. Foundations and Trends in Information Retrieval, 2009; DOI 10.1561/1500000019. Retain original audit’s warning about inconsistent landing-page pagination.

**Identity:** verified. **Confirming URL:** [opened source](https://doi.org/10.1561/1500000019). **Checked:** 2026-10-19. **Claim-bundle support:** **yes**.

BM25 is an established lexical ranking family. It does not perform Latin/German morphology itself, prove ontology equivalence or calibrate cosine confidence thresholds.

**Evidence read:** Publisher abstract via DOI reopened; full text not read. **Report claims:** [GEM-CL-ONTO-083](#gem-cl-onto-083), [GEM-CL-ONTO-085](#gem-cl-onto-085).

### LIT-024 — Reused LightRAG identity

**Citation:** Reuse LIT-024: Zirui Guo, Lianghao Xia, Yanhua Yu, Tu Ao and Chao Huang. LightRAG: Simple and Fast Retrieval-Augmented Generation. arXiv:2410.05779v3, 2025-04-28; first submitted 2024-10-08.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/abs/2410.05779). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

LightRAG combines graph structures and vector representations with dual-level retrieval and incremental updates. This is a real architecture. The report does not establish that all such retrieval is equivalent to preloading an OWL TBox or to DMW’s legacy implementation.

**Evidence read:** Primary abstract reopened. **Report claims:** [GEM-CL-ONTO-001](#gem-cl-onto-001), [GEM-CL-ONTO-081](#gem-cl-onto-081), [GEM-CL-ONTO-100](#gem-cl-onto-100).

### LIT-025 — Reused GraphRAG identity

**Citation:** Reuse LIT-025: Darren Edge, Ha Trinh, Newman Cheng, Joshua Bradley, Alex Chao, Apurva Mody, Steven Truitt, Dasha Metropolitansky, Robert Osazuwa Ness and Jonathan Larson. From Local to Global: A Graph RAG Approach to Query-Focused Summarization. arXiv:2404.16130v2, 2025-02-19.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/abs/2404.16130). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The paper builds entity graphs and community summaries for corpus-wide questions. That differs from authoritative OWL-term lookup. A DMW cost/quality comparison requires a named reproducible baseline, not a blanket GraphRAG label.

**Evidence read:** Primary abstract reopened. **Report claims:** [GEM-CL-ONTO-001](#gem-cl-onto-001), [GEM-CL-ONTO-081](#gem-cl-onto-081), [GEM-CL-ONTO-100](#gem-cl-onto-100).

### LIT-026 — Reused OWL 2 Direct Semantics

**Citation:** Reuse LIT-026: Boris Motik, Peter F. Patel-Schneider and Bernardo Cuenca Grau, editors; Ian Horrocks, Bijan Parsia and Uli Sattler, contributors. OWL 2 Direct Semantics (Second Edition). W3C Recommendation, 2012-12-11.

**Identity:** verified. **Confirming URL:** [opened source](https://www.w3.org/TR/owl2-direct-semantics/). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

Domain/range infer types; missing explicit declarations do not by themselves mean forbidden use. Absence of an inferred disjointness proof does not establish compatibility. Consistency, class satisfiability and entailment are separate checks.

**Evidence read:** Class/property axiom semantics and §2.5 reopened. **Report claims:** [GEM-CL-ONTO-025](#gem-cl-onto-025), [GEM-CL-ONTO-026](#gem-cl-onto-026), [GEM-CL-ONTO-093](#gem-cl-onto-093).

### LIT-043 — Reused FAISS project

**Citation:** Reuse LIT-043 in ../embeddings-and-vector-indexes.md: Meta FAIR and FAISS contributors. Faiss. Official repository, undated living README, retrieved 2026-10-19.

**Identity:** verified. **Confirming URL:** [opened source](https://github.com/facebookresearch/faiss). **Checked:** 2026-10-19. **Claim-bundle support:** **yes**.

FAISS supplies dense-vector similarity search with several index and hardware options. It is the actual indexing family in the RIGOR papers. It is not the canonical ontology store and does not by itself establish DMW retrieval quality.

**Evidence read:** Official README reopened. **Report claims:** [GEM-CL-ONTO-041](#gem-cl-onto-041), [GEM-CL-ONTO-042](#gem-cl-onto-042).

### LIT-066 — Reused MCP tools specification cluster

**Citation:** Reuse LIT-066 in ../agent-skills-mcp-and-sandboxing.md: Model Context Protocol maintainers. Tools, revisions 2026-07-28 and 2025-11-25. Official versioned specifications, retrieved 2026-10-19.

**Identity:** verified. **Confirming URL:** [opened source](https://modelcontextprotocol.io/specification/2026-07-28/server/tools). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The revision exists. Naming rules use SHOULD and do not require onto_ or snake_case. Uniqueness is server-scoped, so a common prefix cannot ensure cross-server disambiguation. Protocol support for structured results does not define ontology semantics or DMW’s tool count.

**Evidence read:** Exact cited revision reopened; tool-name and structured-result sections read. **Report claims:** [GEM-CL-ONTO-091](#gem-cl-onto-091), [GEM-CL-ONTO-092](#gem-cl-onto-092).

### LIT-180 — Agentic tool knowledge graphs

**Citation:** Provisional discovery metadata: Isaiah Onando Mulang’, Johannes Thaller, Tushar Trivedi, Lars Heling and Felix Sasaki. Representing Agentic Tools in Knowledge Graphs for Structure-Aware Tool Discovery Under Tool Overload. GENAIK-NORA, IJCAI-ECAI workshops, 2026. Author/venue metadata was visible in search results but not verified in an opened primary document.

**Identity:** provisional / not independently confirmed. **Attempted URL:** [supplied route](https://openreview.net/pdf?id=7MVoH9Y3mi). **Checked:** 2026-10-19. **Claim-bundle support:** **not verifiable**.

The named work is discoverable, but the available opened responses contain no research evidence. Its identity remains provisional here. The report uses it to support a field-wide transition, tool overload, granularity and stopping diagnostics. Those attributions cannot be accepted from search excerpts.

**Evidence read:** Exact PDF and attachment routes returned verification pages/403. SAP publication catalogue timed out/403. No full text read. **Report claims:** [GEM-CL-ONTO-001](#gem-cl-onto-001), [GEM-CL-ONTO-018](#gem-cl-onto-018), [GEM-CL-ONTO-031](#gem-cl-onto-031).

### LIT-181 — KG-Agent

**Citation:** Jinhao Jiang, Kun Zhou, Wayne Xin Zhao, Yang Song, Chen Zhu, Hengshu Zhu and Ji-Rong Wen. KG-Agent: An Efficient Autonomous Agent Framework for Complex Reasoning over Knowledge Graph. ACL 2025, volume 1, pp. 9505–9523; arXiv:2402.11163 first submitted 2024-02-17.

**Identity:** verified. **Confirming URL:** [opened source](https://aclanthology.org/2025.acl-long.468.pdf). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

A tuned LLaMA2-7B agent uses an executor, memory and extraction/filtering/logic tools. It reports threefold inference speed over StructGPT. Its 7.5% relative CWQ F1 gain is against ReasoningLM. This supports iterative interfaces; it does not isolate tool granularity as the cause of all gains.

**Evidence read:** Publisher PDF, abstract, method, efficiency analysis and result tables; arXiv identity record. **Report claims:** [GEM-CL-ONTO-016](#gem-cl-onto-016), [GEM-CL-ONTO-017](#gem-cl-onto-017), [GEM-CL-ONTO-018](#gem-cl-onto-018).

### LIT-182 — Open Ontologies preprint

**Citation:** Fabio Rovai. Open Ontologies: Tool-Augmented Ontology Engineering with Stable Matching Alignment. arXiv:2605.09184v1, 2026-05-09; preprint, no publisher venue verified.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/html/2605.09184v1). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The preprint reports an ontology-tool experiment and lexical alignment ablations. Its raw-file condition uses file-reading subagents, one model and single runs. The alignment ablation has mostly zero structural signals. Reasoning comparisons use unequal profiles. Its matching procedure is described as score sorting and mutual top selection, not a demonstrated Gale–Shapley implementation.

**Evidence read:** Full HTML, §§3–7, Tables 1–6, especially limitations; abstract and PDF opened separately. **Report claims:** [GEM-CL-ONTO-002](#gem-cl-onto-002), [GEM-CL-ONTO-003](#gem-cl-onto-003), [GEM-CL-ONTO-004](#gem-cl-onto-004), [GEM-CL-ONTO-005](#gem-cl-onto-005), [GEM-CL-ONTO-006](#gem-cl-onto-006), [GEM-CL-ONTO-007](#gem-cl-onto-007), [GEM-CL-ONTO-008](#gem-cl-onto-008), [GEM-CL-ONTO-009](#gem-cl-onto-009), [GEM-CL-ONTO-010](#gem-cl-onto-010), [GEM-CL-ONTO-011](#gem-cl-onto-011), [GEM-CL-ONTO-012](#gem-cl-onto-012).

### LIT-183 — OntoAxiom

**Citation:** Roos M. Bakker, Daan L. Di Scala, Maaike H. T. de Boer and Stephan A. Raaijmakers. Ontology Learning with LLMs: A Benchmark Study on Axiom Identification. arXiv:2512.05594v1, 2025-12-05; preprint.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/html/2512.05594v1). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The original benchmark evaluates subclass, disjoint, subproperty, domain and range identification across nine ontologies. It states 2,771 axioms and 17,118 triples. It does not run Rovai’s later tool conditions. Its authors and title also differ from the bibliography entry supplied inside Rovai’s paper. Treat that derivative reference carefully.

**Evidence read:** Original abstract, benchmark construction and evaluation sections; abstract record also opened. **Report claims:** [GEM-CL-ONTO-003](#gem-cl-onto-003), [GEM-CL-ONTO-013](#gem-cl-onto-013).

### LIT-184 — SIGN whitepaper

**Citation:** Joe Shepherd. Sigil Intelligence Graph Notation: The Knowledge Contract Layer for the Agentic Enterprise. Career Highways, April 2026, version 1.0, first publication; vendor whitepaper.

**Identity:** verified. **Confirming URL:** [opened source](https://50587616.fs1.hubspotusercontent-na1.net/hubfs/50587616/Sales%20Collateral/career-highways-sign-whitepaper.pdf). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The whitepaper reports 379 versus 978 tokens for one knowledge document and 406 versus 818 for a nine-document index. It proposes layered delivery. It supplies no DMW card comparison, accuracy ablation, tokenizer-independent ratio or measured reduction in papal-corpus searches. Its separate approximate 40-document index statement is not the nine-document measurement.

**Evidence read:** PDF cover, §§2.4–2.5 and worked example. **Report claims:** [GEM-CL-ONTO-037](#gem-cl-onto-037), [GEM-CL-ONTO-038](#gem-cl-onto-038), [GEM-CL-ONTO-058](#gem-cl-onto-058).

### LIT-185 — Medieval Entity Linking Corpus project

**Citation:** Universität Münster, project record; principal investigator Jakob Jünger. Medieval Entity Linking Corpus – Die Maschine im Dienst der Mediävistik. Undated living institutional record, retrieved 2026-10-19; listed project period 2027-04-01 to 2029-03-31.

**Identity:** verified. **Confirming URL:** [opened source](https://cris.uni-muenster.de/portal/de/project/198014724). **Checked:** 2026-10-19. **Claim-bundle support:** **no**.

The project plans to connect four historical research collections, including Regesta Imperii. It is a planned corpus project, not an evaluation of DMW. It establishes neither RG’s 160,000-record count nor a no-GPU constraint, and does not verify the report’s specific Latin/German vocabulary pairs.

**Evidence read:** Project description and dates. **Report claims:** [GEM-CL-ONTO-014](#gem-cl-onto-014), [GEM-CL-ONTO-061](#gem-cl-onto-061).

### LIT-186 — LobeHub listing

**Citation:** LobeHub. Open Ontologies, MCP Servers listing. Undated directory page; retrieved 2026-10-19. Individual author and release not verified.

**Identity:** provisional / not independently confirmed. **Attempted URL:** [supplied route](https://lobehub.com/mcp/fabio-rovai-open-ontologies). **Checked:** 2026-10-19. **Claim-bundle support:** **not verifiable**.

No substantive listing evidence was readable. The directory is not a benchmark or a normative definition of reasoning completeness. The report’s tool counts, gates and correctness claims must be checked against a specific implementation revision.

**Evidence read:** Web open failed; direct HTTP 200 returned a short application shell. Canonical implementation is LIT-228. **Report claims:** [GEM-CL-ONTO-005](#gem-cl-onto-005), [GEM-CL-ONTO-024](#gem-cl-onto-024), [GEM-CL-ONTO-052](#gem-cl-onto-052).

### LIT-187 — Open Ontologies launch post

**Citation:** fabio_rovai. MCP tools for AI-native ontology engineering (Rust and Oxigraph). Hacker News item 47356390, living post retrieved 2026-10-19; interface displayed an approximate age, no exact day verified.

**Identity:** verified. **Confirming URL:** [opened source](https://news.ycombinator.com/item?id=47356390). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The developer describes 39 tools and a generate/validate/iterate workflow. Its benchmark promotion is secondary to LIT-182. It is evidence of a launch claim, not independent evaluation or proof that current binaries expose the same count.

**Evidence read:** Post body and comment. **Report claims:** [GEM-CL-ONTO-004](#gem-cl-onto-004), [GEM-CL-ONTO-005](#gem-cl-onto-005).

### LIT-188 — Tencent ontology survey

**Citation:** 本体与AI (account byline). 本体建模规则提取：国内外技术方案整理汇总 [Survey of technical approaches to ontology modelling rule extraction]. Tencent Cloud Developer Community, 2026-09-09 21:06:22 as displayed.

**Identity:** verified. **Confirming URL:** [opened source](https://developer.cloud.tencent.com/article/2740310). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

This secondary overview lists modelling, storage, reasoning and query technologies. It can identify candidate systems. It cannot establish that in-memory Rust Oxigraph or Jena TDB2 is optimal for DMW’s canonical store.

**Evidence read:** Chinese article’s definitions and tool/method overview. **Report claims:** [GEM-CL-ONTO-015](#gem-cl-onto-015).

### LIT-189 — Knowledge Graph Navigator SHACL guide

**Citation:** Knowledge Graph Navigator. SHACL: Validating Knowledge Graphs with Shapes. Undated living guide, retrieved 2026-10-19; no individual author verified.

**Identity:** verified. **Confirming URL:** [opened source](https://www.knowledgegraphnavigator.com/languages/shacl/). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The guide explains shape-based validation and the distinction from OWL inference. It supplies useful orientation, but the normative SHACL specification determines target and constraint behavior. It does not prescribe DMW’s inference profile, budgets, repair success or engine choice.

**Evidence read:** Guide’s targets, constraints and OWL comparison; checked against LIT-016 and LIT-026. **Report claims:** [GEM-CL-ONTO-024](#gem-cl-onto-024), [GEM-CL-ONTO-025](#gem-cl-onto-025), [GEM-CL-ONTO-026](#gem-cl-onto-026).

### LIT-190 — SPINACH

**Citation:** Shicheng Liu, Sina J. Semnani, Harold Triedman, Jialiang Xu, Isaac Dan Zhao and Monica S. Lam. SPINACH: SPARQL-Based Information Navigation for Challenging Real-World Questions. Findings of EMNLP 2024, pp. 15977–16001, ACL; arXiv:2407.11417v2, 2024-10-21.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/html/2407.11417v2). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The agent keeps action history, searches identifiers, inspects entries/examples and executes SPARQL. Search/table caps and 15-plus-15 action budgets are explicit implementation settings. Query execution is not an OWL/SHACL annotation gate. QALD-10’s reported improvement is 10.0%, unlike the report’s 27–31% range for all three QALD datasets.

**Evidence read:** §4 actions/state, output limits, rollback policy; abstract and benchmark results; all four cited manifestations opened. **Report claims:** [GEM-CL-ONTO-019](#gem-cl-onto-019), [GEM-CL-ONTO-020](#gem-cl-onto-020), [GEM-CL-ONTO-021](#gem-cl-onto-021), [GEM-CL-ONTO-022](#gem-cl-onto-022), [GEM-CL-ONTO-023](#gem-cl-onto-023), [GEM-CL-ONTO-031](#gem-cl-onto-031), [GEM-CL-ONTO-040](#gem-cl-onto-040).

### LIT-191 — ARUQULA paper and official implementation cluster

**Citation:** Felix Brei, Lorenz Bühmann, Johannes Frey, Daniel Gerber, Lars-Peter Meyer, Claus Stadler and Kirill Bulert. ARUQULA – An LLM based Text2SPARQL Approach using ReAct and Knowledge Graph Exploration Utilities. First TEXT2SPARQL Challenge at ESWC 2025, CEUR-WS 4094, pp. 49–63; arXiv:2510.02200v1, 2025-10-02. AKSW repository, living README retrieved 2026-10-19.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/abs/2510.02200). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The official project says it builds on SPINACH and reports first in Corporate and DBpedia English, second overall in the 2025 challenge. The report blurs 2025 and 2026. These are Text2SPARQL results, not evidence of an OWL annotation skill’s quality.

**Evidence read:** Abstract and official repository citation/challenge-result section; https://github.com/AKSW/ARUQULA. **Report claims:** [GEM-CL-ONTO-027](#gem-cl-onto-027).

### LIT-192 — SPARQL-LLM challenge paper and repository cluster

**Citation:** Panayiotis Smeros, Vincent Emonet, Ruijie Wang, Ana-Claudia Sima and Tarcisio Mendes de Farias. SPARQL-LLM in the TEXT2SPARQL 2026 Challenge. Second TEXT2SPARQL Challenge, ESWC26 workshop, 2026-05-10 as printed; arXiv:2610.13648v1, 2026-10-09. SIB repository living documentation retrieved 2026-10-19.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/html/2610.13648v1). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The authors report first overall and an up-to-59% relative result. Their approach assembles schema and example context ahead of query time to avoid a data-dependent agent loop. It is positive evidence for retrieval-based context, which weakens the report’s universal replacement narrative. Its languages include English, German and Spanish.

**Evidence read:** Abstract, §§2–3 and result tables; ResearchGate citation page and https://github.com/sib-swiss/sparql-llm also opened. **Report claims:** [GEM-CL-ONTO-028](#gem-cl-onto-028), [GEM-CL-ONTO-029](#gem-cl-onto-029), [GEM-CL-ONTO-062](#gem-cl-onto-062).

### LIT-193 — FastToG paper and repository cluster

**Citation:** Xujian Liang and Zhaoquan Gu. Fast Think-on-Graph: Wider, Deeper and Faster Reasoning of Large Language Model on Knowledge Graph. arXiv:2501.14300v1, 2025-01-24. Official linked code, retrieved 2026-10-19; old dosonleung URL redirects to sherlockl01/FastToG.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/html/2501.14300v1). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

FastToG performs local community search with coarse and language-model pruning. It reports better efficiency in KGQA. Its CWQ table gives 45.0 versus 42.9 for the small-model configuration; the prose’s 4.4% statement is not that CWQ difference. A community-to-text component also uses a trained T5 model.

**Evidence read:** Method, temperature settings and accuracy Tables 1–2; abstract and repository opened. **Report claims:** [GEM-CL-ONTO-030](#gem-cl-onto-030), [GEM-CL-ONTO-032](#gem-cl-onto-032).

### LIT-194 — SemToG thesis

**Citation:** Sugam Mishra. Semantic Think-on-Graph (SemToG): Enhancing GraphRAG through Semantic Community Detection. MS thesis, South Dakota State University, 2025, Electronic Theses and Dissertations 1863; exact award day not stated.

**Identity:** verified. **Confirming URL:** [opened source](https://openprairie.sdstate.edu/etd2/1863/). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The abstract reports 2–5% accuracy gains over FastToG and fewer expansion steps. Its key addition is semantic node/relation embeddings in community detection. It does not support treating SemToG as purely structural pruning or embedding-free traversal.

**Evidence read:** Institutional title, author, abstract and citation. Supplied PDF URL returned 403; full thesis not read. **Report claims:** [GEM-CL-ONTO-033](#gem-cl-onto-033).

### LIT-195 — Proto-OKN official repository

**Citation:** P. W. Rose, B. M. Good, C. A. Nelson, A. M. Saravia-Butler, Y. Shi, A. I. Su and S. E. Baranzini, as the project’s citation spells them. MCP Server Proto-OKN. Software citation year 2025; undated living README retrieved 2026-10-19, no release pinned.

**Identity:** verified. **Confirming URL:** [opened source](https://github.com/sbl-sdsc/mcp-proto-okn). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The README presents a successful example where one URI expands to 1,592 descendants and matches 284 subtypes. Separately it warns that broad expansion can take minutes and can be disabled. It does not say that this exact example exhausted context or failed. The project calls the service beta.

**Evidence read:** Ontology-driven expansion, troubleshooting and software citation sections. **Report claims:** [GEM-CL-ONTO-034](#gem-cl-onto-034), [GEM-CL-ONTO-035](#gem-cl-onto-035).

### LIT-196 — Ontosphere official repository

**Citation:** ThHanke and contributors. Ontosphere. Browser RDF/ontology editor; undated living repository, retrieved 2026-10-19. A full personal author name and pinned release were not verified.

**Identity:** verified. **Confirming URL:** [opened source](https://github.com/ThHanke/ontosphere). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The project documents Konclude WASM, SHACL, provenance and verified repair suggestions. These are implementation claims, not independent production validation. One benchmark explicitly treats a 15-second reasoner timeout as inconsistency detection. That interpretation must not transfer into DMW’s semantic results.

**Evidence read:** Reason/Repair/Validate sections and benchmark caveats. **Report claims:** [GEM-CL-ONTO-036](#gem-cl-onto-036), [GEM-CL-ONTO-053](#gem-cl-onto-053).

### LIT-197 — RIGOR

**Citation:** Mojtaba Nayyeri, Athish A Yogi, Nadeen Fathallah, Ratan Bahadur Thapa, Hans-Michael Tautenhahn, Anton Schnurpel and Steffen Staab. Retrieval-Augmented Generation of Ontologies from Relational Databases. arXiv:2506.01232v1, 2025-06-02; preprint.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/html/2506.01232v1). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

V1 retrieves with all-mpnet-base-v2 and FAISS, uses Manchester fragments and a generator/judge loop, and evaluates consistency with HermiT. MiniLM is used for an evaluation coverage score. The later v2 changes its retrieval encoder and author order. Claims must be attached to the right revision.

**Evidence read:** Exact v1 HTML, §§3.2–3.4, 4.3–4.6 and Tables 2–3. Cited unversioned PDF resolves to a distinct v2 record, LIT-252. **Report claims:** [GEM-CL-ONTO-041](#gem-cl-onto-041), [GEM-CL-ONTO-042](#gem-cl-onto-042), [GEM-CL-ONTO-043](#gem-cl-onto-043), [GEM-CL-ONTO-044](#gem-cl-onto-044), [GEM-CL-ONTO-045](#gem-cl-onto-045).

### LIT-198 — OG-NSD

**Citation:** Efstratios Skaperdas, Kristi Cami and Nick Bassiliades. OG-NSD: Neuro-Symbolic Ontology Drafting from Natural-Language Requirements. LLMs4KGOE at ESWC 2026, CEUR-WS 4246, paper 6; workshop 2026-05-11, PDF publication stamp 2026-08-26.

**Identity:** verified. **Confirming URL:** [opened source](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

This pilot combines drafting with SHACL, optional DL reasoning and competency queries. Repair is not uniformly beneficial. The low-temperature baseline has higher F1 than the best iterative configuration; aggressive policies cause graph growth and failures. Operational token totals are reconstructed estimates, not complete API measurements.

**Evidence read:** Architecture, repair-policy Tables 3–7 and limitations. **Report claims:** [GEM-CL-ONTO-046](#gem-cl-onto-046), [GEM-CL-ONTO-047](#gem-cl-onto-047), [GEM-CL-ONTO-048](#gem-cl-onto-048).

### LIT-199 — Deliberation on Priors

**Citation:** Jie Ma, Ning Qu, Zhitao Gao, Rui Xing, Jun Liu, Hongbin Pei, Jiang Xie, Lingyun Song, Pinghui Wang, Jing Tao and Zhou Su. Deliberation on Priors: Trustworthy Reasoning of Large Language Models on Knowledge Graphs. NeurIPS 2025, proceedings PDF; revision/day not stated in opened text.

**Identity:** verified. **Confirming URL:** [opened source](https://proceedings.neurips.cc/paper_files/paper/2025/file/b33ad9d46ab2a23b6783d954121d26e3-Paper-Conference.pdf). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The work uses structural and constraint priors with supervised tuning and optimization. It is a separate KGQA framework. Citing it as direct evidence for ToG’s method or a three-generation chronology is imprecise.

**Evidence read:** Abstract, method and limitations. **Report claims:** [GEM-CL-ONTO-001](#gem-cl-onto-001), [GEM-CL-ONTO-049](#gem-cl-onto-049).

### LIT-200 — Gu publication profile

**Citation:** alphaXiv. Zhaoquan Gu. Undated public scholarly listing, retrieved 2026-10-19; no document revision.

**Identity:** verified. **Confirming URL:** [opened source](https://www.alphaxiv.org/@zhaoquan-gu). **Checked:** 2026-10-19. **Claim-bundle support:** **not verifiable**.

A publication profile can identify FastToG’s author and link papers. It is not experimental evidence that edge traversal has a particular latency or that DMW needs community pruning.

**Evidence read:** Public publication listing, not private account material. **Report claims:** [GEM-CL-ONTO-032](#gem-cl-onto-032).

### LIT-201 — SkillsLLM listing

**Citation:** SkillsLLM. open-ontologies – MCP Servers on GitHub. Undated living directory, retrieved 2026-10-19; page shows an added date of 2026-05-11.

**Identity:** verified. **Confirming URL:** [opened source](https://skillsllm.com/skill/open-ontologies). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

This directory republishes project information and disclaims certification. It is a discovery route to LIT-228. It cannot establish a protocol requirement, complete DL semantics or verified commit gating.

**Evidence read:** Directory description and its third-party-software notice. **Report claims:** [GEM-CL-ONTO-005](#gem-cl-onto-005), [GEM-CL-ONTO-052](#gem-cl-onto-052).

### LIT-202 — Meyer and colleagues’ ChatGPT experiments

**Citation:** Lars-Peter Meyer, Claus Stadler, Johannes Frey, Norman Radtke, Kurt Junghanns, Roy Meissner, Gordian Dziwis, Kirill Bulert and Michael Martin. LLM-assisted Knowledge Graph Engineering: Experiments with ChatGPT. arXiv:2307.06917v1, 2023-07-13; ESWC 2023 Satellite Events version also represented by the cited ResearchGate page.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/pdf/2307.06917). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

Mondial serialization counts match the report. Five queries per tested model were syntactically valid but none produced the correct result. This is not zero execution success, not a 2026 MCP-wrapper evaluation, and not a universal format ranking. JSON-LD namespace drift is observed; its pretraining explanation is an interpretation.

**Evidence read:** PDF §§4.2–4.3, Tables 2–3; abstract and cited ResearchGate route opened. **Report claims:** [GEM-CL-ONTO-050](#gem-cl-onto-050), [GEM-CL-ONTO-051](#gem-cl-onto-051), [GEM-CL-ONTO-054](#gem-cl-onto-054), [GEM-CL-ONTO-055](#gem-cl-onto-055).

### LIT-203 — ekzhu SPARQL MCP

**Citation:** ekzhu and contributors. mcp-server-sparql. Undated living README, retrieved 2026-10-19; full personal author name and release not verified.

**Identity:** verified. **Confirming URL:** [opened source](https://github.com/ekzhu/mcp-server-sparql). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The server documents a query primitive taking SPARQL and returning JSON. This supports the report’s narrow-wrapper example. It supplies no Mondial success-rate experiment or comparison against a grounded tool suite.

**Evidence read:** README’s query tool and input/output description. **Report claims:** [GEM-CL-ONTO-050](#gem-cl-onto-050).

### LIT-204 — rareba SPARQL MCP

**Citation:** rareba and contributors. sparql-mcp. Undated living README, retrieved 2026-10-19; personal author name and release not verified.

**Identity:** verified. **Confirming URL:** [opened source](https://github.com/rareba/sparql-mcp). **Checked:** 2026-10-19. **Claim-bundle support:** **no**.

The current project includes class/predicate discovery, named graphs, instance samples and LINDAS-specific helpers, alongside read-only queries. Describing it as only an unguided SPARQL primitive is inaccurate for the page checked.

**Evidence read:** Feature list and tool/introspection documentation. **Report claims:** [GEM-CL-ONTO-056](#gem-cl-onto-056).

### LIT-205 — Tool-description forum post

**Citation:** Reddit r/mcp participants. MCP Tool Descriptions Best Practices, post 1ooqeqy. Undated retrieved forum page, checked 2026-10-19; exact author/date not established.

**Identity:** verified. **Confirming URL:** [opened source](https://www.reddit.com/r/mcp/comments/1ooqeqy/mcp_tool_descriptions_best_practices/). **Checked:** 2026-10-19. **Claim-bundle support:** **not verifiable**.

The post is practical advice about descriptions, not a controlled benchmark of tool granularity or evidence that seven tools is optimal. No technical conclusion here relies on the forum.

**Evidence read:** Web tool exposed a forum discussion; direct HTTP response exposed only a shell. **Report claims:** [GEM-CL-ONTO-018](#gem-cl-onto-018), [GEM-CL-ONTO-057](#gem-cl-onto-057).

### LIT-206 — xpSHACL

**Citation:** Gustavo Correa Publio and José Emilio Labra Gayo. xpSHACL: Explainable SHACL Validation using Retrieval-Augmented Generation and Large Language Models. arXiv:2507.08432v1, 2025-07-11; preprint.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/html/2507.08432v1). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The system explains validation results with RAG and language models. It caches explanations, not authoritative inferred ontology answers. The paper does not establish the report’s universal stop/save gate, shortest entailment proof, or three-repair guarantee.

**Evidence read:** Architecture, justification trees, violation-cache and evaluation sections. **Report claims:** [GEM-CL-ONTO-059](#gem-cl-onto-059).

### LIT-207 — DL-ReasonSuite

**Citation:** Müge Oluçoğlu and Okan Bursa. DL-ReasonSuite: A Benchmark for Evaluating Description Logic Reasoning in Large Language Models. Applied Sciences 16(4), 1821, MDPI, published 2026-02-12; DOI 10.3390/app16041821.

**Identity:** verified. **Confirming URL:** [opened source](https://api.crossref.org/works/10.3390/app16041821). **Checked:** 2026-10-19. **Claim-bundle support:** **not verifiable**.

The registry verifies the publication identity and date. The project documents DL-Core, DL-Query and DL-Bridge evaluation. The exact publisher evidence for the report’s Manchester superiority claim was inaccessible. Neither metadata nor the repository overview proves that format is best for DMW.

**Evidence read:** Registration metadata read through direct HTTP; publisher page/PDF/XML blocked (403/429). Official https://github.com/okanss/DL-ReasonSuite README opened. **Report claims:** [GEM-CL-ONTO-060](#gem-cl-onto-060).

### LIT-208 — Keet blog page

**Citation:** C. Maria Keet. Keet blog, page 2: research and modelling, with some relevance for society. Rolling blog archive, retrieved 2026-10-19; no single cited article or stable date.

**Identity:** verified. **Confirming URL:** [opened source](https://keet.wordpress.com/page/2/). **Checked:** 2026-10-19. **Claim-bundle support:** **not verifiable**.

A moving archive is not a precise reference for the report’s claims about nested RDF structures or LLM format comprehension. Its identity is verified, but the intended passage was not pinned. Normative Manchester and RDF evidence is cited separately.

**Evidence read:** Archive page and its visible posts. **Report claims:** [GEM-CL-ONTO-060](#gem-cl-onto-060).

### LIT-209 — Description Logic concept learning

**Citation:** Adrita Barua and Pascal Hitzler. Description Logic Concept Learning using Large Language Models. NeSy 2025, Proceedings of Machine Learning Research 284, pp. 160–178, 2025-09-08–10. Publisher page and official PDF; OpenReview forum is an alternate manifestation.

**Identity:** verified. **Confirming URL:** [opened source](https://proceedings.mlr.press/v284/barua25a.html). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The study generates Manchester class expressions from examples/background and checks them with Pellet. Its loop permits up to three iterations. Reported high accuracy on three ontologies does not make all generated TBox deltas correct. The relation-name condition changes task information as well as formatting.

**Evidence read:** Publisher metadata; exact raw GitHub PDF retrieved and parsed in memory after web tool rejected octet-stream. Method, feedback loop and result tables read. **Report claims:** [GEM-CL-ONTO-063](#gem-cl-onto-063), [GEM-CL-ONTO-064](#gem-cl-onto-064).

### LIT-210 — Early active ontology learning

**Citation:** Matteo Magnini, Ana Ozaki and Riccardo Squarcialupi. Actively Learning Ontologies from LLMs: First Results (Extended Abstract). DL 2024, CEUR-WS 3739, abstract 18, workshop 2024-06-18–21.

**Identity:** verified. **Confirming URL:** [opened source](https://ceur-ws.org/Vol-3739/abstract-18.pdf). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The authors use Manchester syntax for membership queries and report incorrect and inconsistent answers. This supports caution about using model judgments as logic. It is not the later detailed caching/long-question study and is not a proof of format superiority.

**Evidence read:** Full five-page extended abstract, probing and results. **Report claims:** [GEM-CL-ONTO-065](#gem-cl-onto-065).

### LIT-211 — Ontology-guided KG construction comparison

**Citation:** Tiago da Cruz, Bernardo Tavares and Francisco Belo. Ontology Learning and Knowledge Graph Construction: A Comparison of Approaches and Their Impact on RAG Performance. arXiv:2511.05991v1, 2025-11-08, verified in the abstract record; preprint, no venue verified.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/html/2511.05991v1). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The work compares vector RAG, GraphRAG and ontology-guided graph construction. It reports competitive ontology-guided retrieval with chunk information. It can motivate ontology-grounded construction; it does not isolate Turtle as universally most reliable or prove dense graph retrieval unnecessary.

**Evidence read:** Abstract, construction pipeline and comparison methodology. **Report claims:** [GEM-CL-ONTO-066](#gem-cl-onto-066).

### LIT-212 — NeOn-GPT

**Citation:** Nadeen Fathallah, Arunav Das, Stefano De Giorgis, Andrea Poltronieri, Peter Haase and Liubov Kovriguina. NeOn-GPT: A Large Language Model-Powered Pipeline for Ontology Learning. ESWC 2024 Satellite Events, Part I, pp. 36–50, Springer, 2024. Original conference-hosted PDF; ResearchGate author-upload dated 2024-08-04.

**Identity:** verified. **Confirming URL:** [opened source](https://2025.eswc-conferences.org/wp-content/uploads/2024/05/77770034.pdf). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The pipeline translates domain descriptions into Turtle and uses structured workflow support. Its authors still identify procedural reasoning and domain-expertise limits. Selecting Turtle in one pipeline is not a controlled demonstration that it is the most reliable output syntax across systems.

**Evidence read:** Original PDF and cited ResearchGate full-text representation, method and wine evaluation. **Report claims:** [GEM-CL-ONTO-067](#gem-cl-onto-067).

### LIT-213 — Daily.dev C# link

**Citation:** daily.dev. Defining MCP Tools in C#: Attributes, JSON Schema, and Error Handling. Undated link page retrieved 2026-10-19; original author/publication not resolved.

**Identity:** provisional / not independently confirmed. **Attempted URL:** [supplied route](https://daily.dev/posts/defining-mcp-tools-in-c-attributes-json-schema-and-error-handling-a9g2dlmba). **Checked:** 2026-10-19. **Claim-bundle support:** **not verifiable**.

The cited route yielded no readable evidence. It cannot support the report’s parsing-reliability ranking. MCP’s actual structured-result contract is verified in reused LIT-066.

**Evidence read:** HTTP 200, zero usable article text. **Report claims:** [GEM-CL-ONTO-068](#gem-cl-onto-068).

### LIT-214 — OntoExtend

**Citation:** Anna Sofia Lippolis, Mohammad Javad Saeedizade, Stefan Schmid, Simon Blattner, Robin Keskisärkkä, Aldo Gangemi, Eva Blomqvist and Andrea Giovanni Nuzzolese. OntoExtend: A Framework for Requirement-driven and Scalable Ontology Extension with LLMs. arXiv:2607.17963, 2026; opened PDF displays April and July 2026 headers, exact revision not pinned.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/pdf/2607.17963). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The framework retrieves ontology elements and gives the model Turtle snippets. Its default top-k is 20. It validates candidate fragments and reports minor-to-moderate human revisions. This supports scoped proposal drafting, not the report’s fixed k=3, universal format ranking or autonomous adoption.

**Evidence read:** PDF abstract, ontology-element retrieval, validation and human evaluation. **Report claims:** [GEM-CL-ONTO-069](#gem-cl-onto-069).

### LIT-215 — Ontology-driven software engineering

**Citation:** Ihsan Tolga Medeni, Metehan Ünal, Roberto Galizi, Bryan Bartley, Jacob Beal, Chris J. Myers, Prashant Vaidyanathan and Göksel Mısırlı. Ontology-driven software engineering using LLMs for knowledge graphs in engineering biology. bioRxiv, DOI 10.64898/2026.05.29.728869, v2 posted 2026-06-01; not peer reviewed.

**Identity:** verified. **Confirming URL:** [opened source](https://www.biorxiv.org/content/10.64898/2026.05.29.728869v2.full.pdf). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The study builds an SBOL ontology and a software library. It documents ROBOT conversion to Manchester. It does not establish that all listed tools parse Manchester directly or that that syntax is optimal for ontology-lookup cards.

**Evidence read:** Exact PDF successfully retrieved and parsed in memory; web tool failed. Ontology-generation/conversion method read. **Report claims:** [GEM-CL-ONTO-070](#gem-cl-onto-070).

### LIT-216 — Military KG-system comparison

**Citation:** Comparative Analysis of Open Source Knowledge Graph Systems for Military Reconnaissance. Scribd mirror of a document bearing STO-MP-IST-205 pagination. Authors, original publisher URL, year and revision were not independently verified.

**Identity:** provisional / not independently confirmed. **Attempted URL:** [supplied route](https://www.scribd.com/document/1059801206/Comparative-Analysis-of-Open-Source-Knowledge-Graph-Systems-for-Military-Reconnaissance). **Checked:** 2026-10-19. **Claim-bundle support:** **not verifiable**.

The mirrored document surveys editors and reasoners. Its discussion of Manchester includes editor support, but it does not verify Owlready2 parsing or a model-facing performance advantage. Treat metadata and specific software-support claims as unresolved until the original source is found.

**Evidence read:** Web tool exposed mirrored body; direct route only preview. Original primary publication unresolved. **Report claims:** [GEM-CL-ONTO-070](#gem-cl-onto-070).

### LIT-217 — Active learning of EL terminologies

**Citation:** Matteo Magnini, Riccardo Squarcialupi, Martin T. Sterri and Ana Ozaki. Actively Learning EL Terminologies from Large Language Models. ECAI 2025, pp. 1792–1799, Frontiers in Artificial Intelligence and Applications; DOI 10.3233/FAIA251009. Institutional record says 2025; current SAGE page says first online 2026-08-25.

**Identity:** verified. **Confirming URL:** [opened source](https://journals.sagepub.com/doi/10.3233/FAIA251009). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The study observes affirmation on long queries and inconsistent repeated answers. It simplifies/splits eligible queries, applies logical closure and caches the first answer. Caching fixes repeated-answer stability; it does not turn a wrong first answer into truth. The publication-date discrepancy is retained.

**Evidence read:** Original supplied institutional PDF initially opened, later 403. Institutional identity page and publisher full-text §§2–4 read. **Report claims:** [GEM-CL-ONTO-071](#gem-cl-onto-071).

### LIT-218 — OxidOWL

**Citation:** Riccardo Sieve. OxidOWL: Development and Maintenance of OWL DL Reasoners with Coding Agents. DL 2026, CEUR-WS 4230, paper 5; workshop 2026-07-17–19, PDF stamp 2026-07-25. Evaluation names version 0.10.0.

**Identity:** verified. **Confirming URL:** [opened source](https://ceur-ws.org/Vol-4230/dl-paper5.pdf). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

This is a real reasoner-development paper. It tests implementations and discusses shortcomings. It is relevant to format conversion and reasoner validation, but it does not demonstrate that Functional Syntax should be excluded from every language-model prompt.

**Evidence read:** Exact PDF retrieved directly and parsed in memory after web error; official proceedings contents and syntax/evaluation discussion read. **Report claims:** [GEM-CL-ONTO-072](#gem-cl-onto-072).

### LIT-219 — PolicyKG

**Citation:** Ponkrit Kaewsawee, Chaklam Silpasuwanchai and Chutiporn Anutariya. PolicyKG: An Agentic LLM Pipeline for Translating Institutional Policies into SHACL Knowledge Graphs. arXiv:2608.09028v1, 2026-08-10; preprint.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/html/2608.09028v1). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

A deontic intermediate representation and vocabulary registry guide policy-to-SHACL translation. Deterministic translation guarantees structural correctness only for the FOL-mediated subset. Overall syntax validity is 90.5%; semantic correctness is evaluated separately. The small comparison does not certify a significant accuracy advantage over top-k RAG.

**Evidence read:** §§4 and 6.3–6.6; cited alphaXiv summary opened separately. **Report claims:** [GEM-CL-ONTO-073](#gem-cl-onto-073).

### LIT-220 — C3PO

**Citation:** Christopher J. Mungall, Adnan Malik, Daniel R. Korn, Justin T. Reese, Noel M. O’Boyle and Janna Hastings. Chemical classification program synthesis using generative artificial intelligence. arXiv:2505.18470, first submitted 2025-05-24, v2 dated 2025-08-24; later Journal of Cheminformatics 17:152, DOI 10.1186/s13321-025-01092-3. Exact journal revision not treated as the preprint.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/pdf/2505.18470). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The method iteratively writes and tests chemical classifier programs. The checked preprint sets maximum refinement attempts to four. This supports a bounded feedback-loop example. It is not an OWL annotation success guarantee, and the paper also illustrates runs with other attempt counts.

**Evidence read:** Supplied PMC route challenged. Original preprint PDF retrieved directly; refinement method read. Author-deposited journal PDF initially opened but later rate-limited. **Report claims:** [GEM-CL-ONTO-074](#gem-cl-onto-074).

### LIT-221 — Graph-structure thesis

**Citation:** Chris Davis Jaldi. Impact of Graph Structures for RAG Outcomes in LLMs. MS thesis, Wright State University, 2025, 104 pages; exact day unstated.

**Identity:** verified. **Confirming URL:** [opened source](https://corescholar.libraries.wright.edu/etd_all/3039/). **Checked:** 2026-10-19. **Claim-bundle support:** **not verifiable**.

The abstract studies how conceptualization and representation affect path-based reasoning. It does not identify an ontology-population experiment proving the report’s particular synonym-clustering failure mechanism. Identity is verified; detailed claim support remains inaccessible.

**Evidence read:** Institutional abstract and metadata only. Supplied full-text URL returned 403. **Report claims:** [GEM-CL-ONTO-075](#gem-cl-onto-075).

### LIT-222 — Latin-to-German entity linking

**Citation:** Marijke Beersmans, Evelien de Graaf, Julie Nijs, Valeria Irene Boano, Alek Keersmaekers, Mark Depauw, Tim Van de Cruys and Margherita Fantoli. I, RE:Claudius 256: Towards Linking Classical Latin Person Mentions to a Domain-specific Knowledge Base. LT4HALA at LREC 2026, pp. 152–162, ELRA, 2026-05-11.

**Identity:** verified. **Confirming URL:** [opened source](https://aclanthology.org/2026.lt4hala-1.14.pdf). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The study links classical Latin people to a German-language antiquity reference using a trained BLINK retrieval/ranking model. Performance drops for unseen entities. It is useful adjacent evidence about cross-lingual historical linking, not a medieval papal OWL-term benchmark or proof of the given archival translations.

**Evidence read:** Abstract, data/method and error analysis. **Report claims:** [GEM-CL-ONTO-061](#gem-cl-onto-061).

### LIT-223 — Aber-OWL 2

**Citation:** bio-ontology-research-group and contributors. Aber-OWL 2: Distributed ontology query system. Undated living official repository, retrieved 2026-10-19; release/year not pinned.

**Identity:** verified. **Confirming URL:** [opened source](https://github.com/bio-ontology-research-group/aberowl2). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The README reports 162 scoped terms, 122 positives, 40 constructed negatives and 3,231 scored runs. Deterministic exact resolution is a separate condition. These are project-reported biomedical tests; they do not set DMW’s 85% abstention target.

**Evidence read:** README architecture and evaluation table. **Report claims:** [GEM-CL-ONTO-076](#gem-cl-onto-076).

### LIT-224 — LLMs4OL 2025 overview

**Citation:** Hamed Babaei Giglou, Jennifer D’Souza, Nandana Mihindukulasooriya and Sören Auer. LLMs4OL 2025 Overview: The 2nd Large Language Models for Ontology Learning Challenge. Open Conference Proceedings 6, DOI 10.52825/ocp.v6i.2913, published 2025-10-01; ISWC 2025 challenge.

**Identity:** verified. **Confirming URL:** [opened source](https://d-nb.info/1382528000/34). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The overview covers Text2Onto, term typing, taxonomy and non-taxonomic relations. Hybrid and tuned methods perform strongly in some tasks. It supports evaluating task dimensions separately, not a universal 0.70 DMW axiom target or one winning retrieval strategy.

**Evidence read:** Full overview PDF, task definitions/results. The body’s separate LLMs4OL repository link is LIT-254, not silently identified with this overview. **Report claims:** [GEM-CL-ONTO-077](#gem-cl-onto-077).

### LIT-225 — Institutional KG practitioner report

**Citation:** Magnús Smári Smárason. Building an Institutional Knowledge Graph with Neo4j: A Practitioner’s Guide for Small Organisations. Author’s website, 2026-03-23; no numbered revision.

**Identity:** verified. **Confirming URL:** [opened source](https://www.smarason.is/en/blogg/building-institutional-knowledge-graph-neo4j). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The author reports a university graph, SHACL gates and two chatbots tested on 410 questions with model judging. It supplies a practice example. It does not validate 200 papal records, 50 withheld-term cases, or DMW’s thresholds.

**Evidence read:** Web-rendered article, introduction, validation and evaluation sections; direct HTTP gave no article text. **Report claims:** [GEM-CL-ONTO-078](#gem-cl-onto-078).

### LIT-226 — Capability-ontology generation

**Citation:** Luis Miguel Vieira da Silva, Aljosha Köcher, Felix Gehlhoff and Alexander Fay. On the Use of Large Language Models to Generate Capability Ontologies. arXiv:2404.17524, 2024; opened PDF, exact revision and later venue not verified.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/pdf/2404.17524). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The study evaluates generated capability ontologies with syntax, reasoning and shapes. This supports independent formal checks. Its domain and near-error-free examples do not establish a zero hallucinated-IRI rate for DMW.

**Evidence read:** Abstract, RDF/OWL/SHACL checking methodology and error evaluation. **Report claims:** [GEM-CL-ONTO-079](#gem-cl-onto-079).

### LIT-227 — Collaborative role-playing ontology engineering

**Citation:** Andreas Soularidis, Dimitrios Doumanas, Konstantinos Kotis and George A. Vouros. Automating agentic collaborative ontology engineering with role-playing simulation of LLM-powered agents and RAG technology. The Knowledge Engineering Review 40, e10, Cambridge University Press, online 2025-12-19; DOI 10.1017/S026988892510009X.

**Identity:** verified. **Confirming URL:** [opened source](https://www.cambridge.org/core/journals/knowledge-engineering-review/article/automating-agentic-collaborative-ontology-engineering-with-roleplaying-simulation-of-llmpowered-agents-and-rag-technology/C4DFC9BD18020226B4CC763BE7056659). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

LLM4ACOE combines role-playing agents with retrieval of domain documents, OWL documentation and ReAct guidance. It studies generated search-and-rescue ontologies. It does not establish per-document MCP telemetry tooling or a 60–80% saving for DMW.

**Evidence read:** Publisher metadata, abstract, experiment/results and limitations; search for telemetry names. **Report claims:** [GEM-CL-ONTO-080](#gem-cl-onto-080).

### LIT-228 — Open Ontologies official implementation

**Citation:** Fabio Rovai and contributors. Open Ontologies. Undated living GitHub README and ECOSYSTEM.md, retrieved 2026-10-19; current source was not pinned to the preprint revision.

**Identity:** verified. **Confirming URL:** [opened source](https://github.com/fabio-rovai/open-ontologies). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The current repository documents a broader lifecycle and proof-checking implementation. Some tools depend on optional features absent from default binaries. Tool counts and reasoning claims must be tied to builds. Its independent-checker discussion expressly limits what agreement between similar implementations establishes.

**Evidence read:** README’s scope/limitations, optional feature tools and ecosystem governance description. **Report claims:** [GEM-CL-ONTO-005](#gem-cl-onto-005), [GEM-CL-ONTO-052](#gem-cl-onto-052), [GEM-CL-ONTO-081](#gem-cl-onto-081).

### LIT-229 — SQLite FTS5

**Citation:** SQLite project. SQLite FTS5 Extension. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Identity:** verified. **Confirming URL:** [opened source](https://sqlite.org/fts5.html). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

FTS5 supports token search, prefix queries, BM25 and a trigram tokenizer. Trigrams provide substring matching; they do not supply Latin/German morphological analysis. The report combines distinct options without an evaluated tokenizer/query contract.

**Evidence read:** Trigram tokenizer §4.3.4, prefix queries and BM25 documentation. **Report claims:** [GEM-CL-ONTO-083](#gem-cl-onto-083).

### LIT-230 — BGE-M3

**Citation:** BAAI / FlagEmbedding contributors. BAAI/bge-m3 model card. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Identity:** verified. **Confirming URL:** [opened source](https://huggingface.co/BAAI/bge-m3). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The card reports 1,024-dimensional vectors and multiple retrieval modes. This verifies the model identity. It provides no universal sub-8-ms CPU bound. Five thousand float32 vectors alone need 20.48 MB, before runtime, labels or index overhead.

**Evidence read:** Official card’s specifications and usage. **Report claims:** [GEM-CL-ONTO-084](#gem-cl-onto-084).

### LIT-231 — Multilingual MiniLM checkpoint

**Citation:** Sentence Transformers contributors. paraphrase-multilingual-MiniLM-L12-v2 model card. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Identity:** verified. **Confirming URL:** [opened source](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The card gives 384 dimensions and a local SentenceTransformer flow. Five thousand float32 vectors need 7.68 MB of vector bytes. That is not the total resident memory of the index plus encoder. Historical Latin quality and quantized latency remain untested.

**Evidence read:** Card dimensions, pooling, architecture and local encoding example. **Report claims:** [GEM-CL-ONTO-084](#gem-cl-onto-084).

### LIT-232 — Reciprocal Rank Fusion

**Citation:** Gordon V. Cormack, Charles L. A. Clarke and Stefan Büttcher. Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods. SIGIR 2009, ACM, pp. 758–759; DOI 10.1145/1571941.1572114.

**Identity:** verified. **Confirming URL:** [opened source](https://cormack.uwaterloo.ca/cormacksigir09-rrf.pdf). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

RRF combines rank positions rather than uncalibrated retrieval scores. It is a real fusion method with supporting retrieval experiments. The report’s attribution to SPINACH/RIGOR does not establish that either uses its proposed BM25-plus-ONNX configuration.

**Evidence read:** Original author-hosted PDF, ranking formula and experiments; Google Research publication record. **Report claims:** [GEM-CL-ONTO-085](#gem-cl-onto-085).

### LIT-233 — all-MiniLM-L6-v2 checkpoint

**Citation:** Sentence Transformers contributors. all-MiniLM-L6-v2 model card. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Identity:** verified. **Confirming URL:** [opened source](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The model is a real local sentence encoder. Its existence does not make it RIGOR’s retrieval encoder or establish multilingual medieval recall. RIGOR’s MiniLM evaluation use must remain separate from its MPNet retrieval configuration.

**Evidence read:** Official model card’s encoding/usage and dimension description. **Report claims:** [GEM-CL-ONTO-041](#gem-cl-onto-041), [GEM-CL-ONTO-084](#gem-cl-onto-084).

### LIT-234 — ONNX Runtime quantization

**Citation:** Microsoft and ONNX Runtime contributors. Quantize ONNX Models. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Identity:** verified. **Confirming URL:** [opened source](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The official guide documents quantization and explicitly warns that accuracy and speed depend on model and hardware. Quantization can be slower on some devices. It supports an optimization experiment, not the report’s fixed latency or seamless replacement of v1 embeddings.

**Evidence read:** Quantization, accuracy debugging, CPU formats and performance FAQ. **Report claims:** [GEM-CL-ONTO-086](#gem-cl-onto-086).

### LIT-235 — Rust ort

**Citation:** pyke and ort contributors. ort: Fast ML inference and training for ONNX models in Rust. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Identity:** verified. **Confirming URL:** [opened source](https://github.com/pykeio/ort). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The crate offers ONNX Runtime access from Rust. This verifies a deployment option. It neither selects Rust for DMW nor demonstrates the report’s embedding speed on a standard CPU.

**Evidence read:** Official README and runtime description. **Report claims:** [GEM-CL-ONTO-086](#gem-cl-onto-086).

### LIT-236 — Oxigraph

**Citation:** Oxigraph contributors. Oxigraph: SPARQL graph database. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Identity:** verified. **Confirming URL:** [opened source](https://github.com/oxigraph/oxigraph). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

Oxigraph is a graph database implementation with RDF/SPARQL interfaces. It is distinct from Open Ontologies’ reasoner. A database choice alone supplies neither complete OWL DL consistency nor automatic SHACL enforcement.

**Evidence read:** Official README; oxigraph.org landing page had no readable body. **Report claims:** [GEM-CL-ONTO-087](#gem-cl-onto-087).

### LIT-237 — Apache Jena TDB2

**Citation:** Apache Jena / Apache Software Foundation. TDB2. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Identity:** verified. **Confirming URL:** [opened source](https://jena.apache.org/documentation/tdb2/). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

TDB2 stores and queries RDF on a single machine and uses transactions. It is an option for persistence. It is not itself evidence for replacing DMW’s existing canonical versioned content or for the claimed workflow optimum.

**Evidence read:** Official storage/query overview and transaction requirements. **Report claims:** [GEM-CL-ONTO-015](#gem-cl-onto-015), [GEM-CL-ONTO-087](#gem-cl-onto-087).

### LIT-238 — pySHACL

**Citation:** RDFLib/pySHACL contributors. pySHACL: A Python validator for SHACL. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Identity:** verified. **Confirming URL:** [opened source](https://github.com/RDFLib/pySHACL). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The project validates RDF against shapes and exposes configurable inference. This supports using a real validator for candidate graphs. Availability does not imply all nodes were targeted or that a conforming graph uses only canonical identifiers.

**Evidence read:** Official README’s data/shapes inputs, validation and inference options. **Report claims:** [GEM-CL-ONTO-024](#gem-cl-onto-024), [GEM-CL-ONTO-079](#gem-cl-onto-079).

### LIT-239 — OOPS!

**Citation:** María Poveda-Villalón and the OOPS! team. OOPS! OntOlogy Pitfall Scanner! Official service documentation, undated, retrieved 2026-10-19; individual byline on the opened landing page not exhaustive.

**Identity:** verified. **Confirming URL:** [opened source](https://oops.linkeddata.es/). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The service detects ontology-modelling pitfalls. A pitfall finding is not identical to logical inconsistency. The report’s zero-critical target and cosine duplicate threshold are proposed acceptance policies, not guaranteed service outcomes.

**Evidence read:** Service scope and evaluation overview. **Report claims:** [GEM-CL-ONTO-088](#gem-cl-onto-088).

### LIT-240 — LogMap

**Citation:** Ernesto Jiménez-Ruiz and Bernardo Cuenca Grau. LogMap: Logic-Based and Scalable Ontology Matching. ISWC 2011, LNCS 7031, Springer, pp. 273–288; DOI 10.1007/978-3-642-25073-6_18.

**Identity:** verified. **Confirming URL:** [opened source](https://ernestojimenezruiz.github.io/publications/). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

LogMap is a real logic-based matcher. Calling it an embedding-augmented system in the same category as BERTMap is misleading. Its alleged Conference F1 of 0.67 was found as a comparison in Rovai, not independently reproduced or verified against an OAEI campaign report.

**Evidence read:** Author-maintained publication record; exact DOI route failed. BERTMap’s primary discussion also identifies LogMap’s lexical/logic components. **Report claims:** [GEM-CL-ONTO-089](#gem-cl-onto-089).

### LIT-241 — BERTMap

**Citation:** Yuan He, Jiaoyan Chen, Denvar Antonyrajah and Ian Horrocks. BERTMap: A BERT-Based Ontology Alignment System. AAAI 2022, pp. 5684–5691; DOI 10.1609/aaai.v36i5.20510.

**Identity:** verified. **Confirming URL:** [opened source](https://cdn.aaai.org/ojs/20510/20510-13-24523-1-2-20220628.pdf). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

BERTMap tunes a classifier on ontology text, retrieves candidates and extends/repairs mappings. The original evaluation is biomedical, not the report’s cited Conference comparison. The stated 0.71 Conference figure remains a derivative attribution to Rovai.

**Evidence read:** Publisher PDF, abstract, mapping prediction and experiments. **Report claims:** [GEM-CL-ONTO-089](#gem-cl-onto-089).

### LIT-242 — HermiT

**Citation:** HermiT maintainers, University of Oxford. HermiT Reasoner. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Identity:** verified. **Confirming URL:** [opened source](https://www.cs.ox.ac.uk/isg/tools/HermiT/). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

HermiT is a DL reasoner. It supports the need to name actual reasoning semantics. It does not make the OWL-RL timing comparison in LIT-182 an equal-work speed comparison or supply a DMW pass-rate guarantee.

**Evidence read:** Official description of OWL 2 DL reasoning. **Report claims:** [GEM-CL-ONTO-004](#gem-cl-onto-004), [GEM-CL-ONTO-052](#gem-cl-onto-052).

### LIT-243 — Konclude

**Citation:** Konclude contributors. Konclude: parallel tableau-based OWL 2 DL reasoner. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Identity:** verified. **Confirming URL:** [opened source](https://github.com/konclude/Konclude). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The project verifies that a native DL reasoner exists. Browser integration is a separate implementation in LIT-196. A timeout from any backend must be recorded as incomplete execution, not a semantic inconsistency finding.

**Evidence read:** Official README; konclude.com failed in the web tool. **Report claims:** [GEM-CL-ONTO-053](#gem-cl-onto-053).

### LIT-244 — ROBOT conversion

**Citation:** ROBOT contributors. Convert. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Identity:** verified. **Confirming URL:** [opened source](https://robot.obolibrary.org/convert). **Checked:** 2026-10-19. **Claim-bundle support:** **yes**.

ROBOT supports conversion among ontology formats, including Manchester. This supports the bioinformatics paper’s conversion step. It is a tooling capability, not evidence that every triple store accepts Manchester or that an LLM reads it best.

**Evidence read:** Supported output formats and conversion instructions. **Report claims:** [GEM-CL-ONTO-070](#gem-cl-onto-070).

### LIT-245 — Owlready2 format support

**Citation:** Jean-Baptiste Lamy and Owlready2 contributors. Managing ontologies. Owlready2 0.52 documentation, living page retrieved 2026-10-19.

**Identity:** verified. **Confirming URL:** [opened source](https://owlready2.readthedocs.io/en/latest/onto.html). **Checked:** 2026-10-19. **Claim-bundle support:** **no**.

The documentation lists RDF/XML, OWL/XML and N-Triples loading, with RDF/XML/N-Triples saving. It does not list Manchester as a direct parser format. The report’s blanket native support statement requires correction or an explicit external converter.

**Evidence read:** Loading/saving format list and parser limits. **Report claims:** [GEM-CL-ONTO-070](#gem-cl-onto-070).

### LIT-246 — RDFLib

**Citation:** RDFLib contributors. RDFLib documentation, Overview. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Identity:** verified. **Confirming URL:** [opened source](https://rdflib.readthedocs.io/en/stable/). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

RDFLib offers RDF graph processing and several serialization formats. This establishes an ingestion tool, not a universal comparative advantage of Turtle over JSON-LD for every generation task.

**Evidence read:** Official overview and RDF parsing/serialization capabilities; older intro route failed. **Report claims:** [GEM-CL-ONTO-067](#gem-cl-onto-067).

### LIT-247 — LangSmith

**Citation:** LangChain. LangSmith Observability. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Identity:** verified. **Confirming URL:** [opened source](https://www.langchain.com/langsmith/observability). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

LangSmith is a real tracing platform. Its existence does not make external telemetry necessary for DMW, replace the canonical thread log, or establish the report’s per-document token targets.

**Evidence read:** Official tracing/evaluation product description. **Report claims:** [GEM-CL-ONTO-080](#gem-cl-onto-080).

### LIT-248 — OpenCheir ecosystem reference

**Citation:** Fabio Rovai / Open Ontologies contributors. ECOSYSTEM.md, Companion servers: OpenCheir. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Identity:** verified. **Confirming URL:** [opened source](https://github.com/fabio-rovai/open-ontologies/blob/main/ECOSYSTEM.md). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The official ecosystem lists OpenCheir for workflow governance and automatic verdict logging. This is a documented integration claim. Independent deployment, performance and DMW suitability were not tested.

**Evidence read:** Companion-server table and lineage webhook contract; companion link was requested but yielded no separate result. **Report claims:** [GEM-CL-ONTO-080](#gem-cl-onto-080).

### LIT-249 — ReKnoS, misidentified as a different framework

**Citation:** Song Wang, Junhong Lin, Xiaojie Guo, Julian Shun, Jundong Li and Yada Zhu. Reasoning of Large Language Models over Knowledge Graphs with Super-Relations. ICLR 2025, author-hosted conference PDF; exact revision date unstated.

**Identity:** verified. **Confirming URL:** [opened source](https://jshun.csail.mit.edu/Reknos.pdf). **Checked:** 2026-10-19. **Claim-bundle support:** **no**.

The supplied citation is ReKnoS, not StructGPT or a generic static GraphRAG pipeline. It reduces calls through super-relations and supports forward/backward traversal. The report’s attribution should preserve that identity.

**Evidence read:** Cover, super-relation method, efficiency and baseline discussion. **Report claims:** [GEM-CL-ONTO-049](#gem-cl-onto-049).

### LIT-250 — Connected Data promotion

**Citation:** Connected Data, attributed in its text to Fabio Rovai. Open Ontologies promotional post 1575455027960192. Facebook, undated living post retrieved 2026-10-19; exact publication day not verified.

**Identity:** verified. **Confirming URL:** [opened source](https://www.facebook.com/connecteddata/posts/open-ontologiesplan-a-change-to-a-production-ontology-see-every-consequence-befo/1575455027960192/). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The post promotes a vocabulary gate and says tool extraction and raw-file reading reach parity. This conflicts with the preprint’s reported advantage. It is a later promotion, not a replacement controlled experiment. It also correctly raises the possibility of empty-target SHACL passes, which requires a separate coverage check.

**Evidence read:** Web tool failed; direct public HTTP retrieval returned readable post text, including the parity statement. **Report claims:** [GEM-CL-ONTO-082](#gem-cl-onto-082).

### LIT-251 — OWL 2 profiles

**Citation:** Boris Motik, Bernardo Cuenca Grau, Ian Horrocks, Zhe Wu, Achille Fokoue and Carsten Lutz, editors. OWL 2 Web Ontology Language Profiles (Second Edition). W3C Recommendation, 2012-12-11.

**Identity:** verified. **Confirming URL:** [opened source](https://www.w3.org/TR/owl2-profiles/). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

OWL RL is a restricted profile with specified rule-based reasoning conditions. It is not interchangeable with arbitrary OWL 2 DL. The report’s combined RL/DL pass gate must name the accepted profile and engine completeness; unsupported axioms cannot silently count as checked.

**Evidence read:** OWL RL grammar, rule tables and reasoning guarantees. **Report claims:** [GEM-CL-ONTO-052](#gem-cl-onto-052).

### LIT-252 — RIGOR revised preprint

**Citation:** Nadeen Fathallah, Mojtaba Nayyeri, Athish A Yogi, Ratan Bahadur Thapa, Hans-Michael Tautenhahn, Anton Schnurpel and Steffen Staab. Retrieval-Augmented Generation of Ontologies from Relational Databases. arXiv:2506.01232v2, 2026-07-26; abstract record says accepted at ISWC26. This is a separate revision from LIT-197.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/pdf/2506.01232v2). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

V2 uses all-MiniLM-L6-v2, k=3 per source and FAISS. It retrieves ontology, documentation and external-repository texts. Generation ran on two A100 GPUs; no sub-8-ms CPU query result is supplied. Its judge/graph validation and final HermiT/OOPS evaluation remain distinct operations.

**Evidence read:** Supplied unversioned PDF resolved to v2; footer and abstract record confirm revision. Retrieval §3.3, evaluation/resources and validation passages parsed in memory. **Report claims:** [GEM-CL-ONTO-041](#gem-cl-onto-041), [GEM-CL-ONTO-042](#gem-cl-onto-042), [GEM-CL-ONTO-043](#gem-cl-onto-043), [GEM-CL-ONTO-044](#gem-cl-onto-044), [GEM-CL-ONTO-045](#gem-cl-onto-045).

### LIT-253 — Think-on-Graph 2.0 original revision

**Citation:** Shengjie Ma, Chengjin Xu, Xuhui Jiang, Muzhi Li, Huaren Qu, Cehao Yang, Jiaxin Mao and Jian Guo. Think-on-Graph 2.0: Deep and Interpretable Large Language Model Reasoning with Knowledge Graph-guided Retrieval. arXiv:2407.10805v1, 2024-07-15. Separate revision from existing LIT-004’s v7.

**Identity:** verified. **Confirming URL:** [opened source](https://arxiv.org/html/2407.10805v1). **Checked:** 2026-10-19. **Claim-bundle support:** **partly**.

The original revision already couples graph and document retrieval. Its early title and version should not be replaced silently with the later conference metadata. It is evidence for a hybrid retrieval design rather than removal of retrieval.

**Evidence read:** Exact v1 HTML method and abstract; current abstract separately maps to LIT-004. **Report claims:** [GEM-CL-ONTO-090](#gem-cl-onto-090).

### LIT-254 — LLMs4OL original official repository

**Citation:** Hamed Babaei Giglou, Jennifer D’Souza and Sören Auer / LLMs4OL contributors. LLMs4OL: Large Language Models for Ontology Learning. Official repository documenting the ISWC 2023 work; undated living README retrieved 2026-10-19, no commit pinned.

**Identity:** verified. **Confirming URL:** [opened source](https://github.com/HamedBabaei/LLMs4OL). **Checked:** 2026-10-19. **Claim-bundle support:** **yes**.

The repository documents the LLMs4OL programme and ontology-learning tasks. It is a related source to the 2025 challenge overview, not an identical publication. It supports the reality of the named project; current DMW evaluation targets do not follow from it.

**Evidence read:** Exact direct body link opened; README’s task/method and publication references. **Report claims:** [GEM-CL-ONTO-077](#gem-cl-onto-077).

### Complete captured-URL inventory

“U” numbers refer to the one-based URL bullets in the original report’s **URLs in the public share data** appendix. That unchanged appendix retains the exact fragment-bearing and favicon URLs. The table groups only identical resource URLs after removal of the fragment. Every listed U number remains individually traceable. Fragment text, including embedded empty bibliographic JSON, is not accepted as publication metadata.

A discovery-only URL has no numbered/body attribution in this report and was not used for a technical conclusion. Its presence in share data does not show the report read or cited it. Such rows are explicitly unverified, not silently counted as resolved literature. The supplied share provenance URLs are capture metadata, not research citations.

| Raw appendix positions | Resource URL | Citation/evidence disposition |
|---|---|---|
| U001 | [resource](http://googleusercontent.com/immersive_entry_chip/0) | Capture rendering placeholder; not opened; no research evidence. |
| U002 | [resource](http://googleusercontent.com/visual_element_0) | Capture rendering placeholder; not opened; no research evidence. |
| U003 | [resource](http://googleusercontent.com/visual_element_1) | Capture rendering placeholder; not opened; no research evidence. |
| U004 | [resource](https://21st.dev/@heygaia/components/knowledge-graph) | Visual/font/script resource; not opened; no attributed literature claim. |
| U005, U006 | [resource](https://50587616.fs1.hubspotusercontent-na1.net/hubfs/50587616/Sales%20Collateral/career-highways-sign-whitepaper.pdf) | Citation 9: see checked coverage row; LIT-184. |
| U007, U008 | [resource](https://aclanthology.org/2024.findings-emnlp.938.pdf) | Citation 18: see checked coverage row; LIT-190. |
| U009, U010 | [resource](https://aclanthology.org/2024.findings-emnlp.938/) | Citation 20: see checked coverage row; LIT-190. |
| U011, U012 | [resource](https://aclanthology.org/2025.acl-long.468.pdf) | Citation 2: see checked coverage row; LIT-181. |
| U013 | [resource](https://aclanthology.org/2025.findings-emnlp.329.pdf) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U014 | [resource](https://aclanthology.org/2025.findings-naacl.334/) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U015, U016 | [resource](https://aclanthology.org/2026.lt4hala-1.14.pdf) | Citation 63: see checked coverage row; LIT-222. |
| U017 | [resource](https://arxiv.org/abs/2307.06917) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U018, U019 | [resource](https://arxiv.org/abs/2307.07697) | Citation 25: see checked coverage row; LIT-001. |
| U020, U021 | [resource](https://arxiv.org/abs/2402.11163) | Citation 32: see checked coverage row; LIT-181. |
| U022, U023 | [resource](https://arxiv.org/abs/2407.10805) | Citation 26: see checked coverage row; LIT-004. |
| U024, U025 | [resource](https://arxiv.org/abs/2407.11417) | Citation 19: see checked coverage row; LIT-190. |
| U026, U027 | [resource](https://arxiv.org/abs/2501.14300) | Citation 31: see checked coverage row; LIT-193. |
| U028, U029 | [resource](https://arxiv.org/abs/2510.02200) | Citation 23: see checked coverage row; LIT-191. |
| U030, U031 | [resource](https://arxiv.org/abs/2512.05594) | Citation 7: see checked coverage row; LIT-183. |
| U032, U033 | [resource](https://arxiv.org/abs/2605.09184) | Citation 15: see checked coverage row; LIT-182. |
| U034, U035 | [resource](https://arxiv.org/html/2407.10805v1) | Citation 5: see checked coverage row; LIT-253. |
| U036 | [resource](https://arxiv.org/html/2407.11417v1) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U037, U038 | [resource](https://arxiv.org/html/2407.11417v2) | Citation 17: see checked coverage row; LIT-190. |
| U039, U040 | [resource](https://arxiv.org/html/2501.14300v1) | Citation 28: see checked coverage row; LIT-193. |
| U041, U042 | [resource](https://arxiv.org/html/2506.01232v1) | Citation 35: see checked coverage row; LIT-197. |
| U043, U044 | [resource](https://arxiv.org/html/2507.08432v1) | Citation 46: see checked coverage row; LIT-206. |
| U045, U046 | [resource](https://arxiv.org/html/2511.05991v1) | Citation 51: see checked coverage row; LIT-211. |
| U047, U048 | [resource](https://arxiv.org/html/2512.05594v1) | Citation 66: see checked coverage row; LIT-183. |
| U049, U050 | [resource](https://arxiv.org/html/2605.09184v1) | Citation 3: see checked coverage row; LIT-182. |
| U051 | [resource](https://arxiv.org/html/2608.31118v1) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U052 | [resource](https://arxiv.org/html/2610.03518v1) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U053, U054 | [resource](https://arxiv.org/html/2610.13648v1) | Citation 24: see checked coverage row; LIT-192. |
| U055, U056 | [resource](https://arxiv.org/pdf/2307.06917) | Citation 41: see checked coverage row; LIT-202. |
| U057, U058 | [resource](https://arxiv.org/pdf/2404.17524) | Citation 69: see checked coverage row; LIT-226. |
| U059, U060 | [resource](https://arxiv.org/pdf/2506.01232) | Citation 36: see checked coverage row; LIT-252. |
| U061, U062 | [resource](https://arxiv.org/pdf/2605.09184) | Citation 6: see checked coverage row; LIT-182. |
| U063 | [resource](https://arxiv.org/pdf/2606.10934) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U064, U065 | [resource](https://arxiv.org/pdf/2607.17963) | Citation 54: see checked coverage row; LIT-214. |
| U066 | [resource](https://arxiv.org/pdf/2607.23278) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U067 | [resource](https://cdn.atenaeditora.com.br/atenaeditora/artigos_anexos/202610/tTlfUSk6UR1IFygiRpUjdbTTKrkRhKl9Cxkaptzs.pdf) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U068 | [resource](https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js) | Visual/font/script resource; not opened; no attributed literature claim. |
| U069 | [resource](https://cdn.jsdelivr.net/npm/chart.js@4.4.2/dist/chart.umd.min.js) | Visual/font/script resource; not opened; no attributed literature claim. |
| U070 | [resource](https://cdn.jsdelivr.net/npm/chartjs-plugin-annotation@3.0.1/dist/chartjs-plugin-annotation.min.js) | Visual/font/script resource; not opened; no attributed literature claim. |
| U071 | [resource](https://cdn.jsdelivr.net/npm/chartjs-plugin-datalabels@2.2.0/dist/chartjs-plugin-datalabels.min.js) | Visual/font/script resource; not opened; no attributed literature claim. |
| U072 | [resource](https://cdn.tailwindcss.com) | Visual/font/script resource; not opened; no attributed literature claim. |
| U073, U074 | [resource](https://ceur-ws.org/Vol-3739/abstract-18.pdf) | Citation 50: see checked coverage row; LIT-210. |
| U075, U076 | [resource](https://ceur-ws.org/Vol-4230/dl-paper5.pdf) | Citation 58: see checked coverage row; LIT-218. |
| U077, U078 | [resource](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf) | Citation 37: see checked coverage row; LIT-198. |
| U079 | [resource](https://cidoc-crm.org/sites/default/files/CIDOC_Presentation%20Manuscript%20AI.pdf) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U080 | [resource](https://community.obsidian.md/plugins/open-ontologies) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U081, U082 | [resource](https://corescholar.libraries.wright.edu/cgi/viewcontent.cgi?article=4180&context=etd_all) | Citation 62: see checked coverage row; LIT-221. |
| U083, U084 | [resource](https://cris.uni-muenster.de/portal/de/project/198014724) | Citation 10: see checked coverage row; LIT-185. |
| U085, U086 | [resource](https://cris.unibo.it/bitstream/11585/1031712/1/2025-actively-learning-el-terminologies-from-llms.pdf) | Citation 57: see checked coverage row; LIT-217. |
| U087, U088 | [resource](https://d-nb.info/1382528000/34) | Citation 67: see checked coverage row; LIT-224. |
| U089, U090 | [resource](https://daily.dev/posts/defining-mcp-tools-in-c-attributes-json-schema-and-error-handling-a9g2dlmba) | Citation 53: see checked coverage row; LIT-213. |
| U091 | [resource](https://davidchavesfraga.com/outcomes/papers/2026/ilkou2026teaching.pdf) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U092, U093 | [resource](https://developer.cloud.tencent.com/article/2740310) | Citation 13: see checked coverage row; LIT-188. |
| U094 | [resource](https://developer.ecosystem.ai/docs/ontology/data-and-ontology) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U095 | [resource](https://enterprisedna.co/directories/mcp/fabio-rovai-open-ontologies/) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U096 | [resource](https://etyoungsu.tistory.com/196) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U097 | [resource](https://fabiorovai.com/) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U098 | [resource](https://fonts.googleapis.com) | Visual/font/script resource; not opened; no attributed literature claim. |
| U099 | [resource](https://fonts.googleapis.com/css2?family=Open+Sans:wght@400;500;600;700&display=swap) | Visual/font/script resource; not opened; no attributed literature claim. |
| U100 | [resource](https://fonts.googleapis.com/css2?family=Open+Sans:wght@400;500;700&display=swap) | Visual/font/script resource; not opened; no attributed literature claim. |
| U101 | [resource](https://fonts.gstatic.com) | Visual/font/script resource; not opened; no attributed literature claim. |
| U102 | [resource](https://fonts.gstatic.com/s/googlesans/v58/4UaRrENHsxJlGDuGo1OIlJfC6l_24rlCK1Yo_Iq2vgCI.woff2) | Visual/font/script resource; not opened; no attributed literature claim. |
| U103, U104 | [resource](https://github.com/AKSW/ARUQULA) | Citation 22: see checked coverage row; LIT-191. |
| U105 | [resource](https://github.com/HKBU-KnowComp/awesome-operational-grounding) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U106 | [resource](https://github.com/HamedBabaei/LLMs4OL) | Direct body link, opened; LIT-254. |
| U107 | [resource](https://github.com/QuentinCody/wikidata-sparql-mcp-server) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U108, U109 | [resource](https://github.com/ThHanke/ontosphere) | Citation 34: see checked coverage row; LIT-196. |
| U110, U111 | [resource](https://github.com/bio-ontology-research-group/aberowl2) | Citation 64: see checked coverage row; LIT-223. |
| U112, U113 | [resource](https://github.com/dosonleung/FastToG) | Citation 30: see checked coverage row; LIT-193. |
| U114, U115 | [resource](https://github.com/ekzhu/mcp-server-sparql) | Citation 43: see checked coverage row; LIT-203. |
| U116 | [resource](https://github.com/emekaokoye/mcp-rdf-explorer) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U117, U118 | [resource](https://github.com/fabio-rovai/open-ontologies) | Citation 16: see checked coverage row; LIT-228. |
| U119 | [resource](https://github.com/fabio-rovai/open-ontologies/blob/main/CITATION.cff) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U120 | [resource](https://github.com/fabio-rovai/open-ontologies/blob/main/docs/plugins.md) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U121 | [resource](https://github.com/fabio-rovai/open-ontologies/blob/main/docs/windows.md) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U122 | [resource](https://github.com/ogcincubator/ogc-llm-skills/blob/master/bblocks/authoring/tests.md) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U123 | [resource](https://github.com/ogcincubator/ogc-llm-skills/blob/master/bblocks/authoring/validation.md) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U124, U125 | [resource](https://github.com/rareba/sparql-mcp) | Citation 44: see checked coverage row; LIT-204. |
| U126, U127 | [resource](https://github.com/sbl-sdsc/mcp-proto-okn) | Citation 33: see checked coverage row; LIT-195. |
| U128 | [resource](https://github.com/sib-swiss/sparql-llm) | Direct body link, opened; LIT-192 official cluster. |
| U129 | [resource](https://github.com/zjukg/kg-llm-papers) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U130 | [resource](https://home.wonlab.top/en/blog/open-source-projects/186-open-ontologies) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U131 | [resource](https://huggingface.co/papers?q=ontology%20layer) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U132 | [resource](https://iris.poliba.it/retrieve/90ae3cd1-73fb-4f66-aa7a-1fb4809f065d/38%20ciclo-LOCONTE%20Davide.pdf) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U133, U134 | [resource](https://jshun.csail.mit.edu/Reknos.pdf) | Citation 4: see checked coverage row; LIT-249. |
| U135 | [resource](https://keet.wordpress.com/category/ontologies/owl/) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U136, U137 | [resource](https://keet.wordpress.com/page/2/) | Citation 48: see checked coverage row; LIT-208. |
| U138 | [resource](https://lh3.googleusercontent.com/gg/AJWXcNcCtVJrcMkq99O9lxl9fzj6ACm-4ubkVh8E82GFMXCd43iIyITBWNfhKZIEZqYzLhGdI1lKAORuELze9ZH5QjzZTEW664xpx5pBMBCji4Cy9ixEg6OpkHj_rcRsGhgZMMhWBybdfkXrwwZQ0qe8C6JOLxYWKbK2CbYwwO1mz8WYJ9lAzbHi=mp2) | Visual/font/script resource; not opened; no attributed literature claim. |
| U139 | [resource](https://lh3.googleusercontent.com/gg/AJWXcNcCtVJrcMkq99O9lxl9fzj6ACm-4ubkVh8E82GFMXCd43iIyITBWNfhKZIEZqYzLhGdI1lKAORuELze9ZH5QjzZTEW664xpx5pBMBCji4Cy9ixEg6OpkHj_rcRsGhgZMMhWBybdfkXrwwZQ0qe8C6JOLxYWKbK2CbYwwO1mz8WYJ9lAzbHi=s0) | Visual/font/script resource; not opened; no attributed literature claim. |
| U140 | [resource](https://lh3.googleusercontent.com/gg/AJWXcNciZ2H0oTLpJZS0-e3LCxFGQLoFInbhSqyf89Gllel0xtPfnMvkAbv-zhF9qD0bu14zo1PIZS2cpTkNWvKruqggzyvYacolhvD773LnjPCoklEhFDbcyi8-UXcLPARTnJe_JLm2eSVuqfS359FWWpL9WzydMB_GRwcXSN38lTCJZ6GPhR8d=mp2) | Visual/font/script resource; not opened; no attributed literature claim. |
| U141 | [resource](https://lh3.googleusercontent.com/gg/AJWXcNciZ2H0oTLpJZS0-e3LCxFGQLoFInbhSqyf89Gllel0xtPfnMvkAbv-zhF9qD0bu14zo1PIZS2cpTkNWvKruqggzyvYacolhvD773LnjPCoklEhFDbcyi8-UXcLPARTnJe_JLm2eSVuqfS359FWWpL9WzydMB_GRwcXSN38lTCJZ6GPhR8d=s0) | Visual/font/script resource; not opened; no attributed literature claim. |
| U142 | [resource](https://lh3.googleusercontent.com/gg/AJWXcNdTW6F2FdL4zpE4eCxKDQcotSYOJ0FxEbVDzoJ2hTVwgGvOw8HAlIV9JfIUtY8TT221I6kOsUMwF_cwczyX78ypuFNgISwgrMlURUy6AWuPfqKHiS8D18P0_3pEA6tMll4_Gcc_EzBiqPV95ShQqkkuerOJLApDdnUHfJuZo7K4eGJjitjf=mp2) | Visual/font/script resource; not opened; no attributed literature claim. |
| U143 | [resource](https://lh3.googleusercontent.com/gg/AJWXcNdTW6F2FdL4zpE4eCxKDQcotSYOJ0FxEbVDzoJ2hTVwgGvOw8HAlIV9JfIUtY8TT221I6kOsUMwF_cwczyX78ypuFNgISwgrMlURUy6AWuPfqKHiS8D18P0_3pEA6tMll4_Gcc_EzBiqPV95ShQqkkuerOJLApDdnUHfJuZo7K4eGJjitjf=s0) | Visual/font/script resource; not opened; no attributed literature claim. |
| U144 | [resource](https://lh3.googleusercontent.com/gg/AJWXcNdhr4Sk-RIXq9Ktqgsh0-ohKVhGkFbDLfnV822BWhaxMGIraipsYi9xFm8sKZTmkTziX6qnP7ocklfQ4Lgb__KW2jKvSMU7ummYfHWMRKSsd8mU0j15YG4QJCYrDxLNI2s3XsQ7emGSi3F6UC13vwjudY6cLIVmtzzgY8UvjIOjsmbZayKV=mp2) | Visual/font/script resource; not opened; no attributed literature claim. |
| U145 | [resource](https://lh3.googleusercontent.com/gg/AJWXcNdhr4Sk-RIXq9Ktqgsh0-ohKVhGkFbDLfnV822BWhaxMGIraipsYi9xFm8sKZTmkTziX6qnP7ocklfQ4Lgb__KW2jKvSMU7ummYfHWMRKSsd8mU0j15YG4QJCYrDxLNI2s3XsQ7emGSi3F6UC13vwjudY6cLIVmtzzgY8UvjIOjsmbZayKV=s0) | Visual/font/script resource; not opened; no attributed literature claim. |
| U146 | [resource](https://liamjxu.github.io/publications/) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U147, U148 | [resource](https://lobehub.com/mcp/fabio-rovai-open-ontologies) | Citation 11: see checked coverage row; LIT-186. |
| U149 | [resource](https://medium.com/@dewasheesh.rana/ai-ontology-the-missing-semantic-foundation-for-reliable-ai-agents-9233b96f728a) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U150 | [resource](https://medium.com/@visrow/knowledge-graphs-as-mcp-tools-the-new-bridge-for-llm-grounding-ce2e88932249) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U151, U152 | [resource](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) | Citation 8: see checked coverage row; LIT-066. |
| U153 | [resource](https://narrativegoldmine.com/notes/pages/Deep-Research) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U154 | [resource](https://netflixtechblog.com/ontology-driven-observability-building-an-end-to-end-knowledge-graph-at-netflix-scale-421392cf5adf) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U155 | [resource](https://neurips.cc/virtual/2025/poster/115922) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U156, U157 | [resource](https://news.ycombinator.com/item?id=47356390) | Citation 12: see checked coverage row; LIT-187. |
| U158 | [resource](https://obot.ai/resources/learning-center/mcp-tools/) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U159 | [resource](https://op.europa.eu/en/web/endorse-2025/conference-documents) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U160 | [resource](https://opac.regesta-imperii.de/lang_en/anzeige.php?aufsatz=Towards+a+knowledge+base+of+medieval+and+renaissance+geographical+Latin+works%3A+The+IMAGO+ontology&pk=2981385) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U161, U162 | [resource](https://openprairie.sdstate.edu/cgi/viewcontent.cgi?article=2874&context=etd2) | Citation 29: see checked coverage row; LIT-194. |
| U163, U164 | [resource](https://openreview.net/forum?id=ebVC7S5VMF) | Citation 59: see checked coverage row; LIT-209. |
| U165, U166 | [resource](https://openreview.net/pdf?id=7MVoH9Y3mi) | Citation 1: see checked coverage row; LIT-180. |
| U167 | [resource](https://pergamos.lib.uoa.gr/uoa/dl/object/3361928/file.pdf) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U168, U169 | [resource](https://pmc.ncbi.nlm.nih.gov/articles/PMC12490122/) | Citation 61: see checked coverage row; LIT-220. |
| U170 | [resource](https://proceedings.iclr.cc/paper_files/paper/2025/file/830b1abc6d2da85f23d41169fa44d185-Paper-Conference.pdf) | Same conference manifestation documented in original LIT-004 audit; not newly fetched here. |
| U171, U172 | [resource](https://proceedings.neurips.cc/paper_files/paper/2025/file/b33ad9d46ab2a23b6783d954121d26e3-Paper-Conference.pdf) | Citation 38: see checked coverage row; LIT-199. |
| U173, U174 | [resource](https://raw.githubusercontent.com/mlresearch/v284/main/assets/barua25a/barua25a.pdf) | Citation 49: see checked coverage row; LIT-209. |
| U175 | [resource](https://research.manchester.ac.uk/files/2015468482/LLM_survey_2_.pdf) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U176 | [resource](https://scholar.google.com/citations?user=mWomTFkAAAAJ&hl=en) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U177 | [resource](https://scholar.hit.edu.cn/en/publications/fast-think-on-graph-wider-deeper-and-faster-reasoning-of-large-la/) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U178 | [resource](https://sites.google.com/view/llms4ol2025/challenge-overview) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U179, U180 | [resource](https://skillsllm.com/skill/open-ontologies) | Citation 40: see checked coverage row; LIT-201. |
| U321 | [resource](https://vsr.informatik.tu-chemnitz.de/people/walpola/publications/2026-007.pdf) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U322, U323 | [resource](https://www.alphaxiv.org/@zhaoquan-gu) | Citation 39: see checked coverage row; LIT-200. |
| U324 | [resource](https://www.alphaxiv.org/abs/2404.14741) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U325, U326 | [resource](https://www.alphaxiv.org/abs/2407.10805) | Citation 27: see checked coverage row; LIT-004. |
| U327 | [resource](https://www.alphaxiv.org/abs/2501.14300) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U328 | [resource](https://www.alphaxiv.org/abs/2607.17963) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U329, U330 | [resource](https://www.alphaxiv.org/abs/2608.09028) | Citation 60: see checked coverage row; LIT-219. |
| U331 | [resource](https://www.arxiv.org/pdf/2405.13873v3) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U332, U333 | [resource](https://www.biorxiv.org/content/10.64898/2026.05.29.728869v2.full.pdf) | Citation 55: see checked coverage row; LIT-215. |
| U334, U335 | [resource](https://www.cambridge.org/core/journals/knowledge-engineering-review/article/automating-agentic-collaborative-ontology-engineering-with-roleplaying-simulation-of-llmpowered-agents-and-rag-technology/C4DFC9BD18020226B4CC763BE7056659) | Citation 70: see checked coverage row; LIT-227. |
| U336 | [resource](https://www.computer.org/csdl/proceedings-article/transai/2023/580100a141/1TKR2mYiul2) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U337 | [resource](https://www.cto.mil/wp-content/uploads/2025/06/SERC_Handbook-on-Digital-Engineering-with-Ontologies_2.0.pdf) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U338 | [resource](https://www.dbai.tuwien.ac.at/staff/simkus/student-projects.php) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U339 | [resource](https://www.diva-portal.org/smash/record.jsf?faces-redirect=true&language=sv&searchType=SIMPLE&query=&af=%5B%5D&aq=%5B%5B%5D%5D&aq2=%5B%5B%5D%5D&aqe=%5B%5D&pid=diva2%3A1988908&noOfRows=50&sortOrder=author_sort_asc&sortOrder2=title_sort_asc&onlyFullText=false&sf=all) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U340 | [resource](https://www.emergentmind.com/topics/kg-agent) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U341 | [resource](https://www.emergentmind.com/topics/think-on) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U342 | [resource](https://www.exabeam.com/explainers/model-context-protocol/mcp-tools-how-they-work-use-cases-and-best-practices/) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U343, U344 | [resource](https://www.facebook.com/connecteddata/posts/open-ontologiesplan-a-change-to-a-production-ontology-see-every-consequence-befo/1575455027960192/) | Citation 65: see checked coverage row; LIT-250. |
| U345, U346 | [resource](https://www.knowledgegraphnavigator.com/languages/shacl/) | Citation 14: see checked coverage row; LIT-189. |
| U347, U348 | [resource](https://www.mdpi.com/2076-3417/16/4/1821) | Citation 47: see checked coverage row; LIT-207. |
| U349 | [resource](https://www.mdpi.com/2504-4990/7/3/59) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U350 | [resource](https://www.mdpi.com/2673-6470/5/4/56) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U351 | [resource](https://www.mdpi.com/2673-9585/6/3/16) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U352 | [resource](https://www.opentrain.ai/papers/spinach-sparql-based-information-navigation-for-challenging-real-world-questions--arxiv-2407.11417/) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U353 | [resource](https://www.reddit.com/r/LangChain/comments/1u5ph2f/governing_a_stardog_knowledge_graph_from_an/) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U354, U355 | [resource](https://www.reddit.com/r/mcp/comments/1ooqeqy/mcp_tool_descriptions_best_practices/) | Citation 45: see checked coverage row; LIT-205. |
| U356 | [resource](https://www.reddit.com/r/semanticweb/comments/1rpyflr/trying_to_fix_ontologies_once_for_all/) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U357 | [resource](https://www.researchgate.net/publication/319393572_OWL_2_Web_Ontology_Language_Manchester_Syntax) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U358 | [resource](https://www.researchgate.net/publication/327675912_Improving_comprehension_of_Knowledge_Representation_languages_a_case_study_with_Description_Logics) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U359, U360 | [resource](https://www.researchgate.net/publication/379840548_LLM-assisted_Knowledge_Graph_Engineering_Experiments_with_ChatGPT) | Citation 42: see checked coverage row; LIT-202. |
| U361, U362 | [resource](https://www.researchgate.net/publication/382866036_NeOn-GPT_A_Large_Language_Model-Powered_Pipeline_for_Ontology_Learning) | Citation 52: see checked coverage row; LIT-212. |
| U363, U364 | [resource](https://www.researchgate.net/publication/415568339_SPARQL-LLM_in_the_TEXT2SPARQL_2026_Challenge) | Citation 21: see checked coverage row; LIT-192. |
| U365 | [resource](https://www.scitepress.org/Papers/2025/138644/138644.pdf) | Opened during resolution: a different philosophical text-generation paper, not NeOn-GPT. No numbered/body attribution; not used as evidence. |
| U366, U367 | [resource](https://www.scribd.com/document/1059801206/Comparative-Analysis-of-Open-Source-Knowledge-Graph-Systems-for-Military-Reconnaissance) | Citation 56: see checked coverage row; LIT-216. |
| U368 | [resource](https://www.semantic-web-journal.net/system/files/swj3756.pdf) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U369 | [resource](https://www.semanticscholar.org/paper/ARUQULA-An-LLM-based-Text2SPARQL-Approach-using-and-Brei-Buhmann/73cc17447f4f5e35107539b2477ba00aef8b7741) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U370 | [resource](https://www.semanticscholar.org/paper/End-to-End-Ontology-Learning-with-Large-Language-Lo-Jiang/e2ad90e5a1a990615978972bfe6b1f78ad89dc50) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U371 | [resource](https://www.semanticscholar.org/paper/KERAG%3A-Knowledge-Enhanced-Retrieval-Augmented-for-Sun-Sun/05a3899c7480f9c3eab10e680f748c5bbedd4983) | Unnumbered discovery-only URL; not opened in this audit; no claim evidence accepted. |
| U372, U373 | [resource](https://www.smarason.is/en/blogg/building-institutional-knowledge-graph-neo4j) | Citation 68: see checked coverage row; LIT-225. |
| U181, U182, U183, U184, U185, U186, U187, U188, U189, U190, U191, U192, U193, U194, U195, U196, U197, U198, U199, U200, U201, U202, U203, U204, U205, U206, U207, U208, U209, U210, U211, U212, U213, U214, U215, U216, U217, U218, U219, U220, U221, U222, U223, U224, U225, U226, U227, U228, U229, U230, U231, U232, U233, U234, U235, U236, U237, U238, U239, U240, U241, U242, U243, U244, U245, U246, U247, U248, U249, U250, U251, U252, U253, U254, U255, U256, U257, U258, U259, U260, U261, U262, U263, U264, U265, U266, U267, U268, U269, U270, U271, U272, U273, U274, U275, U276, U277, U278, U279, U280, U281, U282, U283, U284, U285, U286, U287, U288, U289, U290, U291, U292, U293, U294, U295, U296, U297, U298, U299, U300, U301, U302, U303, U304, U305, U306, U307, U308, U309, U310, U311, U312, U313, U314, U315, U316, U317, U318, U319, U320 | 140 distinct favicon URLs; exact strings retained at these original positions | Capture UI assets; not opened; no research evidence. |

## Claims and verification limits

### Audited claim ledger

Each ID below is an explicit report claim or a directly attributed inference. Source identities and reported measurements are separate. DMW predictions are labelled as such. Claims about the DMW design are comparisons with supplied documents, not claims that future-dated decisions have happened.

| Claim ID | Verdict | Exact attribution, correction or evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-001"></a>GEM-CL-ONTO-001 | **not verifiable** | §1’s three-generation, field-wide shift is not established by selected examples. No representative trend study was supplied. | [LIT-180](https://openreview.net/pdf?id=7MVoH9Y3mi), [LIT-181](https://aclanthology.org/2025.acl-long.468.pdf), [LIT-199](https://proceedings.neurips.cc/paper_files/paper/2025/file/b33ad9d46ab2a23b6783d954121d26e3-Paper-Conference.pdf), [LIT-249](https://jshun.csail.mit.edu/Reknos.pdf), [LIT-002](https://arxiv.org/abs/2305.09645), [LIT-003](https://arxiv.org/abs/2310.01061), [LIT-024](https://arxiv.org/abs/2410.05779), [LIT-025](https://arxiv.org/abs/2404.16130) |
| <a id="gem-cl-onto-002"></a>GEM-CL-ONTO-002 | **yes** | Rovai reports F1 0.431 without a file, 0.323 with raw-file access and 0.717 through tools. These are author-reported single runs. | [LIT-182](https://arxiv.org/html/2605.09184v1) |
| <a id="gem-cl-onto-003"></a>GEM-CL-ONTO-003 | **partly** | Nine ontologies/five types agree. The original benchmark has 2,771 axioms; Rovai says 3,042. Dataset/version reconciliation is absent. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-183](https://arxiv.org/html/2512.05594v1) |
| <a id="gem-cl-onto-004"></a>GEM-CL-ONTO-004 | **partly** | The 7.5–1,633× timing ratios are printed. They compare different inference profiles and outputs, so are not equivalent-work DL speedups. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-242](https://www.cs.ox.ac.uk/isg/tools/HermiT/) |
| <a id="gem-cl-onto-005"></a>GEM-CL-ONTO-005 | **partly** | Rust/Oxigraph and the historical tool counts are documented. Current tools depend on revision and optional build features; complete DL support is not established by those counts. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-187](https://news.ycombinator.com/item?id=47356390), [LIT-201](https://skillsllm.com/skill/open-ontologies), [LIT-228](https://github.com/fabio-rovai/open-ontologies) |
| <a id="gem-cl-onto-006"></a>GEM-CL-ONTO-006 | **yes** | Rovai’s Anatomy P/R/F1 is 0.963/0.733/0.832. This is alignment, not mention annotation. | [LIT-182](https://arxiv.org/html/2605.09184v1) |
| <a id="gem-cl-onto-007"></a>GEM-CL-ONTO-007 | **yes** | Rovai’s Conference R/F1 is 0.320/0.438. Low lexical overlap is a stated limitation. | [LIT-182](https://arxiv.org/html/2605.09184v1) |
| <a id="gem-cl-onto-008"></a>GEM-CL-ONTO-008 | **partly** | The under-0.004 weight effect is an Anatomy ablation with mostly zero structural signals; it is not a general structural-retrieval result. | [LIT-182](https://arxiv.org/html/2605.09184v1) |
| <a id="gem-cl-onto-009"></a>GEM-CL-ONTO-009 | **no** | Calling the described matching implementation Gale–Shapley is unsupported by its score-sorting/mutual-top description. | [LIT-182](https://arxiv.org/html/2605.09184v1) |
| <a id="gem-cl-onto-010"></a>GEM-CL-ONTO-010 | **no** | One-to-one cross-ontology assignment does not justify forbidding several document mentions from mapping to the same class. This is an incompatible task transfer. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/) |
| <a id="gem-cl-onto-011"></a>GEM-CL-ONTO-011 | **not verifiable** | Thresholds 0.75–0.80 and a 0.85 label penalty are not calibrated for DMW annotation or duplicate rejection. | [LIT-182](https://arxiv.org/html/2605.09184v1) |
| <a id="gem-cl-onto-012"></a>GEM-CL-ONTO-012 | **partly** | The study reports raw-syntax errors. It does not measure attention overload causally; the raw condition used file-reading subagents rather than a controlled prompt. | [LIT-182](https://arxiv.org/html/2605.09184v1) |
| <a id="gem-cl-onto-013"></a>GEM-CL-ONTO-013 | **no** | The original OntoAxiom paper does not supply Rovai’s later tool ablation; its author metadata also differs from Rovai’s reference. | [LIT-183](https://arxiv.org/html/2512.05594v1) |
| <a id="gem-cl-onto-014"></a>GEM-CL-ONTO-014 | **no** | Citation 10 does not establish 160,000 papal records or no-GPU hardware. Those constraints come from supplied DMW intent, not that external project. | [LIT-185](https://cris.uni-muenster.de/portal/de/project/198014724) |
| <a id="gem-cl-onto-015"></a>GEM-CL-ONTO-015 | **not verifiable** | Replacing the canonical store with in-memory Oxigraph/Jena as the optimal architecture is a proposal, not an evaluated DMW conclusion. | [LIT-188](https://developer.cloud.tencent.com/article/2740310), [LIT-237](https://jena.apache.org/documentation/tdb2/) |
| <a id="gem-cl-onto-016"></a>GEM-CL-ONTO-016 | **yes** | KG-Agent reports threefold inference speed over StructGPT in its tested setting; it tunes a 7B model. | [LIT-181](https://aclanthology.org/2025.acl-long.468.pdf) |
| <a id="gem-cl-onto-017"></a>GEM-CL-ONTO-017 | **partly** | KG-Agent’s 7.5% relative CWQ F1 comparison is against ReasoningLM. Attributing it solely to unified tool definitions overstates causality. | [LIT-181](https://aclanthology.org/2025.acl-long.468.pdf) |
| <a id="gem-cl-onto-018"></a>GEM-CL-ONTO-018 | **not verifiable** | The cited works do not establish tool granularity as the primary determinant of all agent stability, or prove overload from every multi-tool design. | [LIT-180](https://openreview.net/pdf?id=7MVoH9Y3mi), [LIT-181](https://aclanthology.org/2025.acl-long.468.pdf), [LIT-190](https://arxiv.org/html/2407.11417v2), [LIT-205](https://www.reddit.com/r/mcp/comments/1ooqeqy/mcp_tool_descriptions_best_practices/) |
| <a id="gem-cl-onto-019"></a>GEM-CL-ONTO-019 | **yes** | SPINACH has five actions and retains action/observation history rather than a growing subgraph state. | [LIT-190](https://arxiv.org/html/2407.11417v2) |
| <a id="gem-cl-onto-020"></a>GEM-CL-ONTO-020 | **yes** | The SPINACH abstract reports at least 38.1% F1 improvement over its best listed baseline. Preserve the authors’ metric wording. | [LIT-190](https://arxiv.org/html/2407.11417v2) |
| <a id="gem-cl-onto-021"></a>GEM-CL-ONTO-021 | **no** | The reported QALD-7/9+/10 improvements are 31.0%, 27.0% and 10.0%. The report’s 27–31% range excludes the actual QALD-10 result. | [LIT-190](https://arxiv.org/html/2407.11417v2) |
| <a id="gem-cl-onto-022"></a>GEM-CL-ONTO-022 | **yes** | SPINACH limits search output to eight entities/four properties and large query tables to first/last five rows. | [LIT-190](https://arxiv.org/html/2407.11417v2) |
| <a id="gem-cl-onto-023"></a>GEM-CL-ONTO-023 | **yes** | Its policy budgets 15 actions plus rollback allowance, with 30 total actions. These are study settings. | [LIT-190](https://arxiv.org/html/2407.11417v2) |
| <a id="gem-cl-onto-024"></a>GEM-CL-ONTO-024 | **yes** | OWL inference and SHACL validation are different checks. Concrete candidate graphs need data, shapes, targets and inference configuration. | [LIT-016](https://www.w3.org/TR/shacl/), [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/), [LIT-189](https://www.knowledgegraphnavigator.com/languages/shacl/), [LIT-238](https://github.com/RDFLib/pySHACL) |
| <a id="gem-cl-onto-025"></a>GEM-CL-ONTO-025 | **no** | Domain/range and inherited property relevance are not closed lists of permitted predicates. A domain/range mismatch need not be an OWL inconsistency. | [LIT-016](https://www.w3.org/TR/shacl/), [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/) |
| <a id="gem-cl-onto-026"></a>GEM-CL-ONTO-026 | **no** | No explicit disjointness proof does not entail compatibility. A Boolean-only tool result loses unknown, unsupported, timeout and not-run states. | [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/), [LIT-251](https://www.w3.org/TR/owl2-profiles/) |
| <a id="gem-cl-onto-027"></a>GEM-CL-ONTO-027 | **partly** | ARUQULA’s repository reports the stated first/first/second ranks for 2025. Labeling the result ambiguously as 2025/2026 is inaccurate. | [LIT-191](https://arxiv.org/abs/2510.02200) |
| <a id="gem-cl-onto-028"></a>GEM-CL-ONTO-028 | **partly** | SPARQL-LLM reports first overall among eight approaches and up to 59% relative improvement. Detailed tables use F1, and several entries are variants rather than eight independent designs. | [LIT-192](https://arxiv.org/html/2610.13648v1) |
| <a id="gem-cl-onto-029"></a>GEM-CL-ONTO-029 | **no** | SPARQL-LLM is evidence against a universal agent-loop replacement narrative: it explicitly preassembles retrieval context to avoid that loop. | [LIT-192](https://arxiv.org/html/2610.13648v1) |
| <a id="gem-cl-onto-030"></a>GEM-CL-ONTO-030 | **no** | FastToG’s small-model CWQ table is 45.0 versus 42.9, a 2.1-point gap. Its prose’s 4.4% must not be relabeled a CWQ result. | [LIT-193](https://arxiv.org/html/2501.14300v1) |
| <a id="gem-cl-onto-031"></a>GEM-CL-ONTO-031 | **partly** | SPINACH supports identifier search, entry inspection, examples and execution. It does not implement the report’s mandatory OWL/SHACL validation or mapped_terms state header. | [LIT-190](https://arxiv.org/html/2407.11417v2) |
| <a id="gem-cl-onto-032"></a>GEM-CL-ONTO-032 | **yes** | FastToG uses coarse/fine pruning and temperatures 0.4/0.1 for pruning/reasoning. These are experiment settings, not DMW defaults. | [LIT-193](https://arxiv.org/html/2501.14300v1) |
| <a id="gem-cl-onto-033"></a>GEM-CL-ONTO-033 | **partly** | SemToG’s institutional abstract reports 2–5% gains and fewer steps. Full methods were inaccessible; it adds semantic embeddings, not just structural pruning. | [LIT-194](https://openprairie.sdstate.edu/etd2/1863/) |
| <a id="gem-cl-onto-034"></a>GEM-CL-ONTO-034 | **yes** | Proto-OKN documents 1,592 descendants and 284 matched subtypes in its example. | [LIT-195](https://github.com/sbl-sdsc/mcp-proto-okn) |
| <a id="gem-cl-onto-035"></a>GEM-CL-ONTO-035 | **no** | That example is presented as successful. The README separately warns broad expansion can be slow; it does not document context exhaustion for this example. | [LIT-195](https://github.com/sbl-sdsc/mcp-proto-okn) |
| <a id="gem-cl-onto-036"></a>GEM-CL-ONTO-036 | **partly** | Ontosphere documents browser reasoning, shapes and provenance/repair interfaces. The claimed production maturity and single-diagnosis effectiveness were not independently demonstrated. | [LIT-196](https://github.com/ThHanke/ontosphere) |
| <a id="gem-cl-onto-037"></a>GEM-CL-ONTO-037 | **yes** | SIGN reports 406/818 index tokens and 379/978 full-document tokens for its examples. | [LIT-184](https://50587616.fs1.hubspotusercontent-na1.net/hubfs/50587616/Sales%20Collateral/career-highways-sign-whitepaper.pdf) |
| <a id="gem-cl-onto-038"></a>GEM-CL-ONTO-038 | **not verifiable** | The extrapolated 4,500-token ontology card equivalent, 35–50% saving over compact JSON and highest-comprehension ranking were not measured. | [LIT-184](https://50587616.fs1.hubspotusercontent-na1.net/hubfs/50587616/Sales%20Collateral/career-highways-sign-whitepaper.pdf) |
| <a id="gem-cl-onto-039"></a>GEM-CL-ONTO-039 | **not verifiable** | Batching four mentions may reduce calls arithmetically, but 60–75% end-to-end inference savings were not tested for DMW. | [LIT-190](https://arxiv.org/html/2407.11417v2) |
| <a id="gem-cl-onto-040"></a>GEM-CL-ONTO-040 | **not verifiable** | SPINACH’s output caps are documented; the report attributes a separate causal reliability improvement without an isolated truncation ablation. | [LIT-190](https://arxiv.org/html/2407.11417v2) |
| <a id="gem-cl-onto-041"></a>GEM-CL-ONTO-041 | **partly** | RIGOR v1 uses MPNet for retrieval and MiniLM for evaluation. The cited current PDF is v2 and does use MiniLM retrieval. The report mixes revisions. | [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-252](https://arxiv.org/pdf/2506.01232v2), [LIT-233](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) |
| <a id="gem-cl-onto-042"></a>GEM-CL-ONTO-042 | **partly** | V2 explicitly sets k=3 per source. Both revisions retrieve ontology, external-repository and documentation context, broader than labels/definitions alone. | [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-252](https://arxiv.org/pdf/2506.01232v2) |
| <a id="gem-cl-onto-043"></a>GEM-CL-ONTO-043 | **partly** | Both RIGOR revisions report generation on two A100 GPUs. MiniLM feasibility is plausible, but no CPU-only DMW latency/re-indexing measurement is given. | [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-252](https://arxiv.org/pdf/2506.01232v2) |
| <a id="gem-cl-onto-044"></a>GEM-CL-ONTO-044 | **partly** | RIGOR’s generator/judge loop, graph checks and final HermiT/OOPS evaluations are real, but are not one uniform automated reasoner gate. | [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-252](https://arxiv.org/pdf/2506.01232v2) |
| <a id="gem-cl-onto-045"></a>GEM-CL-ONTO-045 | **yes** | RIGOR reports better quality than its baseline/non-iterative variants; v1 and v2 use different setups, databases and author order. | [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-252](https://arxiv.org/pdf/2506.01232v2) |
| <a id="gem-cl-onto-046"></a>GEM-CL-ONTO-046 | **yes** | OG-NSD combines drafting, SHACL, optional DL checks, competency questions and structured repair feedback. | [LIT-198](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf) |
| <a id="gem-cl-onto-047"></a>GEM-CL-ONTO-047 | **no** | OG-NSD does not show repair uniformly beating one-shot drafting: baseline F1 0.4769 exceeds the best iterative 0.3427; aggressive repair can collapse quality. | [LIT-198](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf) |
| <a id="gem-cl-onto-048"></a>GEM-CL-ONTO-048 | **no** | The claimed universal zero-critical-before-stop gate is not OG-NSD’s only stop policy; it explicitly tests max-iteration and unstable repair exits. | [LIT-198](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf) |
| <a id="gem-cl-onto-049"></a>GEM-CL-ONTO-049 | **no** | Citation 4 is ReKnoS, not StructGPT; citation 38 is Deliberation on Priors, not the original ToG paper. The supplied identities must not be swapped. | [LIT-249](https://jshun.csail.mit.edu/Reknos.pdf), [LIT-199](https://proceedings.neurips.cc/paper_files/paper/2025/file/b33ad9d46ab2a23b6783d954121d26e3-Paper-Conference.pdf) |
| <a id="gem-cl-onto-050"></a>GEM-CL-ONTO-050 | **no** | The Mondial result is 0/5 correct answers with 5/5 syntactically valid queries, not zero execution success, and it predates the cited MCP wrappers. | [LIT-202](https://arxiv.org/pdf/2307.06917), [LIT-203](https://github.com/ekzhu/mcp-server-sparql), [LIT-204](https://github.com/rareba/sparql-mcp) |
| <a id="gem-cl-onto-051"></a>GEM-CL-ONTO-051 | **yes** | The Mondial table gives Turtle 5,339; Functional 9,696; Manchester 11,336; RDF/XML 17,179; JSON-LD 47,229 tokens. | [LIT-202](https://arxiv.org/pdf/2307.06917) |
| <a id="gem-cl-onto-052"></a>GEM-CL-ONTO-052 | **no** | Oxigraph, OWL RL, partial tableaux and full DL reasoners cannot be interchanged as one complete consistency gate. Profile/feature coverage must be explicit. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-228](https://github.com/fabio-rovai/open-ontologies), [LIT-236](https://github.com/oxigraph/oxigraph), [LIT-242](https://www.cs.ox.ac.uk/isg/tools/HermiT/), [LIT-251](https://www.w3.org/TR/owl2-profiles/) |
| <a id="gem-cl-onto-053"></a>GEM-CL-ONTO-053 | **no** | Ontosphere’s benchmark treating a timeout as inconsistency detection cannot justify a deterministic semantic verdict. Timeout is incomplete evidence. | [LIT-196](https://github.com/ThHanke/ontosphere), [LIT-243](https://github.com/konclude/Konclude) |
| <a id="gem-cl-onto-054"></a>GEM-CL-ONTO-054 | **partly** | Meyer documents JSON-LD/schema namespace drift. The report’s causal claim about dominant web pretraining is not an experimentally isolated explanation. | [LIT-202](https://arxiv.org/pdf/2307.06917) |
| <a id="gem-cl-onto-055"></a>GEM-CL-ONTO-055 | **partly** | Turtle is smallest among the listed Mondial serializations. That does not make JSON-LD destructive or Turtle universally most reliable for all models/tasks. | [LIT-202](https://arxiv.org/pdf/2307.06917) |
| <a id="gem-cl-onto-056"></a>GEM-CL-ONTO-056 | **no** | Current rareba/sparql-mcp includes introspection and specialized helpers. It is not solely unguided raw SPARQL. | [LIT-204](https://github.com/rareba/sparql-mcp) |
| <a id="gem-cl-onto-057"></a>GEM-CL-ONTO-057 | **not verifiable** | Seven tools, an onto_ namespace and every listed field/default/cap are design proposals, not an empirically optimal suite. | [LIT-180](https://openreview.net/pdf?id=7MVoH9Y3mi), [LIT-205](https://www.reddit.com/r/mcp/comments/1ooqeqy/mcp_tool_descriptions_best_practices/), [LIT-066](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) |
| <a id="gem-cl-onto-058"></a>GEM-CL-ONTO-058 | **not verifiable** | Thirty–fifty core terms, a 400-token papal index and 50–70% fewer searches are untested DMW predictions. | [LIT-184](https://50587616.fs1.hubspotusercontent-na1.net/hubfs/50587616/Sales%20Collateral/career-highways-sign-whitepaper.pdf) |
| <a id="gem-cl-onto-059"></a>GEM-CL-ONTO-059 | **no** | xpSHACL explains violations and caches explanations; it does not establish the report’s mandatory stop/save gate or shortest OWL entailment chain. | [LIT-206](https://arxiv.org/html/2507.08432v1) |
| <a id="gem-cl-onto-060"></a>GEM-CL-ONTO-060 | **partly** | Manchester is used in real studies and has an official grammar. Claims of highest LLM readability/comprehension lack an equivalent-information format benchmark; DL-ReasonSuite full text was blocked. | [LIT-015](https://www.w3.org/TR/owl2-manchester-syntax/), [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-207](https://api.crossref.org/works/10.3390/app16041821), [LIT-208](https://keet.wordpress.com/page/2/), [LIT-209](https://proceedings.mlr.press/v284/barua25a.html), [LIT-210](https://ceur-ws.org/Vol-3739/abstract-18.pdf) |
| <a id="gem-cl-onto-061"></a>GEM-CL-ONTO-061 | **partly** | The Latin linking paper supports cross-lingual difficulty and unseen-entity failures. It concerns classical people/antiquity, not medieval papal classes or the supplied translation pairs. | [LIT-185](https://cris.uni-muenster.de/portal/de/project/198014724), [LIT-222](https://aclanthology.org/2026.lt4hala-1.14.pdf) |
| <a id="gem-cl-onto-062"></a>GEM-CL-ONTO-062 | **partly** | SPARQL-LLM uses examples and schema context. The evidence does not support reducing every schema representation to labels/comments alone. | [LIT-192](https://arxiv.org/html/2610.13648v1) |
| <a id="gem-cl-onto-063"></a>GEM-CL-ONTO-063 | **partly** | Barua reports near-perfect o3-mini accuracy in a reasoner-checked concept-learning setup. This is not universal 100% logical validity of DMW annotations. | [LIT-209](https://proceedings.mlr.press/v284/barua25a.html) |
| <a id="gem-cl-onto-064"></a>GEM-CL-ONTO-064 | **yes** | The checked Barua method permits up to three iterations before marking an expression invalid. | [LIT-209](https://proceedings.mlr.press/v284/barua25a.html) |
| <a id="gem-cl-onto-065"></a>GEM-CL-ONTO-065 | **partly** | The 2024 active-learning abstract tests incorrect/inconsistent answers. The detailed long-query/caching account belongs to the later EL-terminology study. | [LIT-210](https://ceur-ws.org/Vol-3739/abstract-18.pdf), [LIT-217](https://journals.sagepub.com/doi/10.3233/FAIA251009) |
| <a id="gem-cl-onto-066"></a>GEM-CL-ONTO-066 | **partly** | The ontology-guided construction comparison supports graph-grounded RAG. It does not isolate a universal Turtle output advantage or elimination of graph retrieval. | [LIT-211](https://arxiv.org/html/2511.05991v1) |
| <a id="gem-cl-onto-067"></a>GEM-CL-ONTO-067 | **partly** | NeOn-GPT emits Turtle and RDFLib can ingest RDF. The cited pipeline does not compare all output formats under controlled conditions. | [LIT-212](https://2025.eswc-conferences.org/wp-content/uploads/2024/05/77770034.pdf), [LIT-246](https://rdflib.readthedocs.io/en/stable/) |
| <a id="gem-cl-onto-068"></a>GEM-CL-ONTO-068 | **not verifiable** | The Daily.dev page provided no readable evidence for JSON’s claimed highest parsing reliability. | [LIT-213](https://daily.dev/posts/defining-mcp-tools-in-c-attributes-json-schema-and-error-handling-a9g2dlmba) |
| <a id="gem-cl-onto-069"></a>GEM-CL-ONTO-069 | **yes** | OntoExtend supplies retrieved Turtle snippets and validates candidate fragments; the paper calls for human revision before integration. | [LIT-214](https://arxiv.org/pdf/2607.17963) |
| <a id="gem-cl-onto-070"></a>GEM-CL-ONTO-070 | **no** | ROBOT conversion to Manchester is documented; Owlready2’s direct parser list does not include Manchester. The blanket tooling-support claim is wrong. | [LIT-215](https://www.biorxiv.org/content/10.64898/2026.05.29.728869v2.full.pdf), [LIT-216](https://www.scribd.com/document/1059801206/Comparative-Analysis-of-Open-Source-Knowledge-Graph-Systems-for-Military-Reconnaissance), [LIT-244](https://robot.obolibrary.org/convert), [LIT-245](https://owlready2.readthedocs.io/en/latest/onto.html) |
| <a id="gem-cl-onto-071"></a>GEM-CL-ONTO-071 | **partly** | The later EL study reports long-query affirmation and repeated-answer variation. First-answer caching stabilizes repetition, not truth or logical completeness. | [LIT-217](https://journals.sagepub.com/doi/10.3233/FAIA251009) |
| <a id="gem-cl-onto-072"></a>GEM-CL-ONTO-072 | **partly** | OxidOWL is real and tests reasoners. It does not justify excluding Functional Syntax from every model prompt. | [LIT-218](https://ceur-ws.org/Vol-4230/dl-paper5.pdf) |
| <a id="gem-cl-onto-073"></a>GEM-CL-ONTO-073 | **no** | PolicyKG’s deterministic subset is 351/351 structurally correct, but full-corpus syntax is 401/443 (90.5%). ‘Eliminates syntactic errors entirely’ overgeneralizes. | [LIT-219](https://arxiv.org/html/2608.09028v1) |
| <a id="gem-cl-onto-074"></a>GEM-CL-ONTO-074 | **partly** | The checked C3PO preprint configures four refinement attempts; other illustrated runs differ. This is a program-synthesis setting, not a universal ontology repair cap. | [LIT-220](https://arxiv.org/pdf/2505.18470) |
| <a id="gem-cl-onto-075"></a>GEM-CL-ONTO-075 | **not verifiable** | The Wright State abstract studies graph representation. The attributed ontology-population/synonym-blindness mechanism could not be checked in its blocked full text. | [LIT-221](https://corescholar.libraries.wright.edu/etd_all/3039/) |
| <a id="gem-cl-onto-076"></a>GEM-CL-ONTO-076 | **yes** | Aber-OWL 2’s README reports 3,231 runs over 162 terms (122 positive, 40 negative). These are project-reported, not DMW measurements. | [LIT-223](https://github.com/bio-ontology-research-group/aberowl2) |
| <a id="gem-cl-onto-077"></a>GEM-CL-ONTO-077 | **yes** | LLMs4OL 2025 evaluates distinct learning subtasks including typing, taxonomy and non-taxonomic relations. | [LIT-224](https://d-nb.info/1382528000/34) |
| <a id="gem-cl-onto-078"></a>GEM-CL-ONTO-078 | **not verifiable** | The 200-record gold set, 150/50 split, one–two withheld terms and 30–50 competency questions are proposed study sizes, not validated sampling requirements. | [LIT-225](https://www.smarason.is/en/blogg/building-institutional-knowledge-graph-neo4j), [LIT-223](https://github.com/bio-ontology-research-group/aberowl2) |
| <a id="gem-cl-onto-079"></a>GEM-CL-ONTO-079 | **no** | SHACL/OWL checks alone do not guarantee zero unknown IRIs. Intended vocabulary membership and shape-target coverage need explicit checks; fresh individual IRIs must remain possible. | [LIT-016](https://www.w3.org/TR/shacl/), [LIT-226](https://arxiv.org/pdf/2404.17524), [LIT-238](https://github.com/RDFLib/pySHACL), [LIT-250](https://www.facebook.com/connecteddata/posts/open-ontologiesplan-a-change-to-a-production-ontology-see-every-consequence-befo/1575455027960192/) |
| <a id="gem-cl-onto-080"></a>GEM-CL-ONTO-080 | **partly** | LangSmith and an OpenCheir ecosystem integration are real. The Cambridge paper does not establish the report’s specific telemetry mechanism or token targets. | [LIT-227](https://www.cambridge.org/core/journals/knowledge-engineering-review/article/automating-agentic-collaborative-ontology-engineering-with-roleplaying-simulation-of-llmpowered-agents-and-rag-technology/C4DFC9BD18020226B4CC763BE7056659), [LIT-247](https://www.langchain.com/langsmith/observability), [LIT-248](https://github.com/fabio-rovai/open-ontologies/blob/main/ECOSYSTEM.md) |
| <a id="gem-cl-onto-081"></a>GEM-CL-ONTO-081 | **no** | Agentic lookup does not itself eliminate index synchronization drift, guarantee proofs for every annotation or remove all hardware constraints. The proposed hybrid still has derived indexes. | [LIT-228](https://github.com/fabio-rovai/open-ontologies), [LIT-024](https://arxiv.org/abs/2410.05779), [LIT-025](https://arxiv.org/abs/2404.16130) |
| <a id="gem-cl-onto-082"></a>GEM-CL-ONTO-082 | **yes** | The readable Connected Data post explicitly says raw-file and tool extraction reach parity, conflicting with the preprint advantage. Neither result was independently reproduced. | [LIT-250](https://www.facebook.com/connecteddata/posts/open-ontologiesplan-a-change-to-a-production-ontology-see-every-consequence-befo/1575455027960192/) |
| <a id="gem-cl-onto-083"></a>GEM-CL-ONTO-083 | **no** | FTS5 trigrams are substring matching, not Latin/German stemming. Prefix matching and tokenizer choice need separate configuration. | [LIT-229](https://sqlite.org/fts5.html) |
| <a id="gem-cl-onto-084"></a>GEM-CL-ONTO-084 | **partly** | Under 10 MB can cover 5,000 384-D float32 vectors (7.68 MB), not 1,024-D BGE-M3 vectors (20.48 MB) or the complete encoder/index process. | [LIT-230](https://huggingface.co/BAAI/bge-m3), [LIT-231](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) |
| <a id="gem-cl-onto-085"></a>GEM-CL-ONTO-085 | **partly** | RRF is an established rank-fusion method. The proposed lexical/dense composition and its attribution to SPINACH/RIGOR are not verified implementations. | [LIT-232](https://cormack.uwaterloo.ca/cormacksigir09-rrf.pdf) |
| <a id="gem-cl-onto-086"></a>GEM-CL-ONTO-086 | **not verifiable** | Sub-8-ms quantized query embeddings on a standard CPU have no reproducible hardware/model/tokenizer/thread benchmark in the cited evidence. | [LIT-230](https://huggingface.co/BAAI/bge-m3), [LIT-231](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2), [LIT-234](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html), [LIT-235](https://github.com/pykeio/ort) |
| <a id="gem-cl-onto-087"></a>GEM-CL-ONTO-087 | **no** | An RDF store is not automatically an OWL DL reasoner or SHACL gate. The report’s database/validator interchangeability is incorrect. | [LIT-236](https://github.com/oxigraph/oxigraph), [LIT-237](https://jena.apache.org/documentation/tdb2/) |
| <a id="gem-cl-onto-088"></a>GEM-CL-ONTO-088 | **not verifiable** | Zero critical pitfalls, under-5% redundant proposals and cosine >0.85 as duplicate rejection are uncalibrated DMW policies. | [LIT-239](https://oops.linkeddata.es/) |
| <a id="gem-cl-onto-089"></a>GEM-CL-ONTO-089 | **partly** | BERTMap uses tuned text representations; LogMap is lexical/logic-based. The quoted Conference scores are derivative comparisons in Rovai, not independently checked benchmark results. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-240](https://ernestojimenezruiz.github.io/publications/), [LIT-241](https://cdn.aaai.org/ojs/20510/20510-13-24523-1-2-20220628.pdf) |
| <a id="gem-cl-onto-090"></a>GEM-CL-ONTO-090 | **partly** | ToG reports six-of-nine best results; both ToG-2 revisions couple graph/text retrieval. None proves all vector retrieval fails on formal constraints. | [LIT-001](https://arxiv.org/abs/2307.07697), [LIT-004](https://arxiv.org/abs/2407.10805), [LIT-253](https://arxiv.org/html/2407.10805v1) |
| <a id="gem-cl-onto-091"></a>GEM-CL-ONTO-091 | **partly** | MCP naming advice says SHOULD, allows several ASCII punctuation characters, and scopes uniqueness to a server. It does not require snake_case or collision-proof onto_ prefixes. | [LIT-066](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) |
| <a id="gem-cl-onto-092"></a>GEM-CL-ONTO-092 | **yes** | The cited MCP revision supports declared input schemas, optional output schemas and structured results. DMW separately requires both schemas under its older protocol. | [LIT-066](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) |
| <a id="gem-cl-onto-093"></a>GEM-CL-ONTO-093 | **no** | A shortest asserted subclass path is not a general explanation of OWL entailment or consistency. Inherited properties, restrictions and shape targets need distinct evidence bases. | [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/), [LIT-251](https://www.w3.org/TR/owl2-profiles/) |
| <a id="gem-cl-onto-094"></a>GEM-CL-ONTO-094 | **not verifiable** | Annotation 6+3 calls, proposal 10+4 calls, 2,500/6,000 context tokens and 600-token response caps are untested workflow settings. | [LIT-190](https://arxiv.org/html/2407.11417v2), [LIT-209](https://proceedings.mlr.press/v284/barua25a.html) |
| <a id="gem-cl-onto-095"></a>GEM-CL-ONTO-095 | **not verifiable** | Example papal IRIs, usage count 412, scores 0.94/0.78 and cardinalities are illustrative. They were not verified against canonical DMW data. | [LIT-185](https://cris.uni-muenster.de/portal/de/project/198014724) |
| <a id="gem-cl-onto-096"></a>GEM-CL-ONTO-096 | **not verifiable** | Two empty searches and t−2 oscillation are proposed heuristics. No cited study calibrates those rules for DMW. | [LIT-198](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf), [LIT-217](https://journals.sagepub.com/doi/10.3233/FAIA251009) |
| <a id="gem-cl-onto-097"></a>GEM-CL-ONTO-097 | **not verifiable** | A verification-token commit lock and queue behavior are proposed server contracts, not existing DMW behavior demonstrated by MCP or these projects. | [LIT-066](https://modelcontextprotocol.io/specification/2026-07-28/server/tools), [LIT-228](https://github.com/fabio-rovai/open-ontologies) |
| <a id="gem-cl-onto-098"></a>GEM-CL-ONTO-098 | **partly** | The proposed precision/recall-gap/utilization formulas are usable definitions. They need zero-denominator rules, task-specific IRI roles and alternative valid gold annotations; negative-grounding accuracy is not precision. | [LIT-223](https://github.com/bio-ontology-research-group/aberowl2), [LIT-224](https://d-nb.info/1382528000/34) |
| <a id="gem-cl-onto-099"></a>GEM-CL-ONTO-099 | **not verifiable** | Targets P≥0.92/0.96, MTR≤0.10, abstention≥0.85, F1≥0.70, CQ≥90%, LER≥0.40 and 100% after four repairs are unvalidated DMW goals. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-198](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf), [LIT-223](https://github.com/bio-ontology-research-group/aberowl2), [LIT-224](https://d-nb.info/1382528000/34) |
| <a id="gem-cl-onto-100"></a>GEM-CL-ONTO-100 | **not verifiable** | At most 3.5 calls/4,000 tokens per document and 60–80% savings against GraphRAG were not tested on a shared DMW baseline. | [LIT-193](https://arxiv.org/html/2501.14300v1), [LIT-227](https://www.cambridge.org/core/journals/knowledge-engineering-review/article/automating-agentic-collaborative-ontology-engineering-with-roleplaying-simulation-of-llmpowered-agents-and-rag-technology/C4DFC9BD18020226B4CC763BE7056659), [LIT-024](https://arxiv.org/abs/2410.05779), [LIT-025](https://arxiv.org/abs/2404.16130) |
| <a id="gem-cl-onto-101"></a>GEM-CL-ONTO-101 | **no** | The report’s phase-two server ONNX replacement conflicts with supplied local-first and v1 sentence-transformers-first intent. This is a design comparison, not a literature performance finding. | [LIT-234](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html), [LIT-235](https://github.com/pykeio/ort) |
| <a id="gem-cl-onto-102"></a>GEM-CL-ONTO-102 | **partly** | Splitting search misses from selection drops is a useful proposed diagnostic. It is not by itself proof of a single cause; gold ambiguity and validator/configuration errors also matter. | [LIT-180](https://openreview.net/pdf?id=7MVoH9Y3mi), [LIT-223](https://github.com/bio-ontology-research-group/aberowl2) |
| <a id="gem-cl-onto-103"></a>GEM-CL-ONTO-103 | **no** | Taxonomic cycles, missing domains or cosine similarity are not automatically logical inconsistencies. Pitfalls, policy checks, unsatisfiable classes and consistency require separate results. | [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/), [LIT-239](https://oops.linkeddata.es/) |

### Could not verify

- **LIT-180, citation 1:** exact OpenReview PDF and attachment routes returned verification/403 responses. The API route was inaccessible; the SAP publication catalogue timed out or returned 403. Title/author/venue searches found a plausible work, but search excerpts were used only for discovery. **Suspected invention flag: not established.** The report’s causal claims remain unverified.
- **LIT-186, citation 11:** LobeHub returned a web error and a 200 application shell through direct retrieval. The repository is resolved separately. No listing text was read.
- **LIT-207, citation 47:** MDPI HTML/PDF/XML returned 403/429 or tool errors. DOI 10.3390/app16041821 did not open through the web tool. Direct Crossref registration metadata verifies authors/title/date; the official project was opened. The inaccessible publisher text cannot establish comparative Manchester superiority.
- **LIT-213, citation 53:** the Daily.dev route returned 200 with no usable article body. The original author/article and its claimed parsing evidence remain unresolved.
- **LIT-216, citation 56:** Scribd exposed a mirrored body through the web tool, but the original publisher URL, complete metadata and the specific software-support attribution remain unresolved. A mirror title is not an independently verified publication identity.
- **LIT-194 and LIT-221, citations 29 and 62:** exact institutional PDF routes returned 403. Institutional abstract pages resolved identities. Detailed thesis methods were not read. Abstract reporting is explicitly distinguished from full-text evidence.
- **LIT-209, citation 59:** the OpenReview forum challenged the fetch. The PMLR record and exact official PDF resolved the work. The web tool rejected the raw PDF’s octet-stream content type; direct in-memory PDF parsing succeeded.
- **LIT-220, citation 61:** PMC returned a browser challenge. The original arXiv PDF and abstract resolved the preprint and four-attempt method. An author-deposited journal PDF initially opened, but later returned 429/202. The journal and preprint are not silently treated as identical revisions.
- **LIT-215 and LIT-218:** web fetches failed, while exact PDF URLs succeeded through direct retrieval and were parsed in memory. Their successful reads are recorded; no inaccessible-full-text claim is made.
- **LIT-217:** the institutional PDF initially opened, then returned 403. The institution’s metadata and publisher full text succeeded. Their 2025 conference-year / 2026 online-publication discrepancy is retained.
- **LIT-250:** the web tool failed, but direct public retrieval yielded the post’s text. The parity statement is an observed promotion claim, not an independently replicated benchmark.
- **Supplementary failed routes:** oxigraph.org yielded no readable body, so its official GitHub README was used. konclude.com failed, so the official Konclude repository was used. An older RDFLib introduction route failed; its documentation overview worked. The LogMap DOI and BERTMap’s initial publisher download route failed; an author publication record and the publisher’s alternate PDF worked. The first RRF DOI open failed; the author PDF and Google Research record worked.
- **Corrected discovery error:** an initial mistyped BERTMap arXiv identifier, `2112.104162`, failed. It was not used as evidence or assigned an ID. The original paper was resolved to the publisher PDF, DOI 10.1609/aaai.v36i5.20510.
- **No claimed empirical DMW result was verified.** Scores, rates, card sizes, call budgets, token savings and CPU latency are proposals unless the ledger explicitly identifies a published measurement in another setting.

No named work is proven fabricated by these checks. The strong problems are incorrect attributions, mixed revisions, unsupported universality and untested transfer. The actual MCP 2026-07-28 revision exists; it is not an invented date. Empty-target validation, one-to-one mention matching, blanket Manchester parser support and complete-RL/DL equivalence are concrete feature/semantics problems.

### Original evidence and inferences

Original evidence includes published tables, explicit implementation settings, standards and the project’s own stated limits. No benchmark was rerun. The following are audit inferences: a cross-ontology assignment constraint can suppress valid repeated mention types; one passing SHACL report can miss intended nodes; derived hybrid indexes still require version identity; and a successful parser/reasoner call does not prove domain correctness. Their semantic basis is LIT-016/LIT-026 and their application to DMW is advice.

A proposed gate must distinguish known class/property identifiers from new ABox individuals. It must distinguish absent assertions from negative entailment. It must also distinguish OWL consistency from satisfiability of each class, SHACL conformance, shape-target coverage, competency-query results and policy lint findings. Timeouts and unsupported features remain incomplete checks.

The report’s controller, batching, pinning and evaluation ideas are testable. They are not decisions. A canonical trace should record operational choices and evidence summaries, not require private reasoning traces. Pruning model context must not erase the authoritative Thread log.

## Report conclusions and DMW comparison notes

The report proposes seven ontology tools. Search finds candidates; term cards expose metadata and logical restrictions; bounded slices and property inspection add context; validators feed corrections back to the agent; proposals stay separate from annotations. It favors compact hybrid cards for reads and Turtle for writes. It proposes local-looking but server-hosted lexical/dense term retrieval, fixed call/token budgets, a frequent-term prompt index and a three-tier gold-set evaluation.

The earlier audit’s main conclusions remain: typed bounded reads are plausible, semantic checks stay separate, and DMW performance is untested. This report adds more examples and numerical targets but does not establish a universal replacement for retrieval. RIGOR v2 supports a small MiniLM/k=3 retrieval design; v1 does not have that configuration. SPARQL-LLM explicitly advocates preassembled retrieval context. OG-NSD shows harmful repair policies. Open Ontologies’ later promotion states parity where its preprint reports a tool advantage. These conflicts must survive synthesis.

Comparison basis: [Johannes’s supplied intent](../../../sources/johannes-intent-2026-10-20.md); [processes P-3–P-15](../../../components/processes.md); [vector search V-1–V-8](../../../components/vector-search.md); [capabilities CAP-1–CAP-5](../../../components/capabilities.md); [threads T-4/T-5/T-14](../../../components/threads.md); [connector CN-4–CN-6](../../../components/connector.md); [MCP endpoint](../../../components/mcp-endpoint.md); [content D-9/D-15](../../../components/content.md). ADRs read: [0007](../../../adr/0007-thread-log-and-agent-sessions.md), [0008](../../../adr/0008-steps-and-workflows-as-pinned-definitions.md), [0015](../../../adr/0015-tools-run-on-the-hosts-connector.md), [0016](../../../adr/0016-skills-as-versioned-agent-skills.md), [0017](../../../adr/0017-capabilities-as-discovered-facts.md), [0018](../../../adr/0018-curated-artifacts-and-local-derived-data.md). ADR-0007 is marked accepted; the others are marked proposed. Supplied future date labels are not new approvals.

Protocol comparison: the opened **2026-07-28** tools page requires request `_meta` fields for protocol version, client information and capabilities. Its structured results may be any JSON value. DMW’s written **2025-11-25** endpoint uses `initialize` and version headers and returns object-shaped structured content. A newer tool-name rule or result shape is not an implicit migration instruction. The old and new revision paths were opened separately. [LIT-066: 2026 tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools), [2025 tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools).

### Actionable recommendations

All comparisons concern the written design and supplied intent. No implementation change is authorized by a literature result. Each suggestion leaves decisions with Johannes.

- **GEM-REC-ONTO-01 — agrees with the design. Start with the existing skill.** Processes P-11 already supplies search, cards, slices and usage inspection. **Suggestion:** Refine the versioned skill over those interfaces; propose a new operation only for a measured gap. [Design reference](../../../components/processes.md).
- **GEM-REC-ONTO-02 — design differs (tool contracts). Map the seven proposed tools.** The report replaces existing names and folds proposals/checks into new endpoints. **Suggestion:** Map operations onto search_ontology_terms, read_term_cards, read_ontology_slice, find_term_usage, run_checks and propose_change_set before suggesting additions. [Design reference](../../../components/mcp-endpoint.md).
- **GEM-REC-ONTO-03 — new idea not yet covered. Search across languages and fields.** Exact label/IRI matching misses aliases, inflections and alternate scholarly terminology. **Suggestion:** Evaluate configurable language-tagged alt-label/definition fields and record matched field, match type and source version. [Design reference](../../../components/content.md).
- **GEM-REC-ONTO-04 — agrees with the design. Batch and bound reads.** P-11 already batches cards; endpoint limits already exist. **Suggestion:** Measure query/card batches and stable pagination, with explicit truncation; keep call and payload limits as workflow data. [Design reference](../../../components/processes.md).
- **GEM-REC-ONTO-05 — new idea not yet covered. Explain property relevance.** The applicable-property proposal mixes domains, restrictions and shape targets. **Suggestion:** Return each relevance basis and asserted/inferred origin; do not present a closed permission list. [Design reference](../../../components/content.md).
- **GEM-REC-ONTO-06 — agrees with the design. Keep complete source axioms.** Content D-15 preserves reached blank-node structures. **Suggestion:** Suppress hub expansion if useful, but retain whole restrictions/lists and distinguish omitted relations from absent axioms. [Design reference](../../../components/content.md).
- **GEM-REC-ONTO-07 — new idea not yet covered. Test read/write rendering.** Hybrid Manchester cards are plausible; a universal best format is unproved. **Suggestion:** Compare equivalent JSON, Turtle and hybrid cards on a pinned route; preserve exact RDF and a deterministic renderer. [Design reference](../../../components/content.md).
- **GEM-REC-ONTO-08 — agrees with the design. Keep Turtle mutations and review.** Content D-9 stores canonical Turtle and proposals already use based_on versions. **Suggestion:** Use parsable Turtle or typed templates behind existing proposal contracts, with explicit prefixes and optimistic version checks. [Design reference](../../../components/content.md).
- **GEM-REC-ONTO-09 — new idea not yet covered. Separate validation dimensions.** A single conforms/compatible flag cannot express vocabulary, targeting, entailment, consistency and satisfiability. **Suggestion:** Report independent statuses plus not_run, unsupported and timeout, with exact engine/profile/import/data/shape versions. [Design reference](../../../components/processes.md).
- **GEM-REC-ONTO-10 — new idea not yet covered. Check intended coverage and vocabulary.** SHACL can pass when no intended focus nodes are selected. **Suggestion:** Check target coverage and canonical class/property identifiers separately; allow valid fresh individual IRIs under the output contract. [Design reference](../../../components/mcp-endpoint.md).
- **GEM-REC-ONTO-11 — new idea not yet covered. Bind verification to the candidate.** The proposed verification token needs a precise scope and stale-result policy. **Suggestion:** Bind a candidate digest, all input versions, check configuration and outcome to any gate, then recheck changed inputs before merge. [Design reference](../../../components/threads.md).
- **GEM-REC-ONTO-12 — agrees with the design. Keep authoritative evidence logs.** ADR-0007 and threads T-14 make recorded facts authoritative. **Suggestion:** Log exact reads, cache-served results, selected hits, check outcomes and output versions; treat LangSmith/OpenCheir as optional diagnostics. [Design reference](../../../components/threads.md).
- **GEM-REC-ONTO-13 — agrees with the design. Expose bounded stopping states.** P-9/P-11 and connector loops already bound work. **Suggestion:** Record mapped/gap/unverified coverage and end explicitly on completion, budget exhaustion or human review; do not force guesses. [Design reference](../../../components/processes.md).
- **GEM-REC-ONTO-14 — new idea not yet covered. Test loop heuristics.** Repeated-call, zero-gain and oscillation signals are useful but uncalibrated. **Suggestion:** Cache immutable repeats, track changed evidence/cursors and allow justified retries; calibrate cutoffs per workflow. [Design reference](../../../components/processes.md).
- **GEM-REC-ONTO-15 — design differs (embedding priority). Preserve v1 first.** Johannes explicitly asks for the existing sentence-transformers embedding flow before replacements. **Suggestion:** Carry the v1 checkpoint, preprocessing, vector mapping and few-shot behavior through a local adapter, then compare optional retrieval changes. [Design reference](../../../sources/johannes-intent-2026-10-20.md).
- **GEM-REC-ONTO-16 — design differs (execution location). Keep derived search local.** The report puts an ONNX index on the CPU-only server; V-5/ADR-0018 put vectors and indexes on the host. **Suggestion:** Keep canonical ontology reads/checks server-owned and derived embeddings local, with manifests and recorded hits. [Design reference](../../../components/vector-search.md).
- **GEM-REC-ONTO-17 — agrees with the design. Discover model/runtime facts.** CAP-1–CAP-5 and ADR-0017 reject hardcoded provider/model assumptions. **Suggestion:** Record checkpoint, tokenizer, dimensions, quantization and observed hardware latency; do not ship a fixed MiniLM/BGE performance promise. [Design reference](../../../components/capabilities.md).
- **GEM-REC-ONTO-18 — new idea not yet covered. Evaluate lexical/dense fusion.** RRF is a valid candidate; trigram matching is not linguistic stemming. **Suggestion:** Test configured lexical, dense and fused rankings after preserving v1, with a documented tokenizer and original-text source maps. [Design reference](../../../components/vector-search.md).
- **GEM-REC-ONTO-19 — design differs (matching cardinality). Avoid one-to-one mention assignment.** Cross-ontology matching differs from document annotation, where mentions may share a class. **Suggestion:** Reserve assignment constraints for explicitly one-to-one alignment tasks; rank annotation candidates independently and calibrate abstention. [Design reference](../../../components/vector-search.md).
- **GEM-REC-ONTO-20 — agrees with the design. Keep extraction and modelling distinct.** Johannes asks for two workflow versions, not merely strict/suggest prompts. **Suggestion:** Use lookup for annotation/extraction and a separate reviewed TBox proposal path with evidence, duplicate checks and impact analysis. [Design reference](../../../sources/johannes-intent-2026-10-20.md).
- **GEM-REC-ONTO-21 — new idea not yet covered. Version any core vocabulary cache.** The report’s pinned 400-token core index has no measured coverage. **Suggestion:** Derive a reviewed/version-bound frequent-term index and invalidate by manifest; test its recall and gains before pinning it. [Design reference](../../../adr/0018-curated-artifacts-and-local-derived-data.md).
- **GEM-REC-ONTO-22 — new idea not yet covered. Build a stratified evaluation.** The proposed 200/150/50 sizes and every success target are hypotheses. **Suggestion:** Compare preserved v1, lexical lookup, optional hybrid and eager context on the same frozen data/routes; stratify language, rarity, ambiguity and genuine gaps. [Design reference](../../../components/vector-search.md).
- **GEM-REC-ONTO-23 — new idea not yet covered. Separate retrieval from application quality.** Search misses and selection drops are useful diagnostics but can have several causes. **Suggestion:** Measure recall/rank, inspected/used evidence, valid identifiers, exact spans, relation direction, checks and curator acceptance separately. [Design reference](../../../components/threads.md).
- **GEM-REC-ONTO-24 — new idea not yet covered. Measure actual operational cost.** Published settings do not establish 3.5 calls, 4,000 tokens or 60–80% savings. **Suggestion:** Record p50/p95 calls, tokens, latency, repairs and cache hits on named hardware, with uncertainty and a reproducible baseline. [Design reference](../../../components/capabilities.md).
- **GEM-REC-ONTO-25 — agrees with the design. Keep reviewed execution boundaries.** The report’s Rust/WASM examples do not authorize a runtime replacement; ADR-0015 proposes reviewed Node subprocesses and names their limits. **Suggestion:** Retain the reviewed Node contract; propose stronger OS/WASM isolation separately if unreviewed trials or host-less work is needed. [Design reference](../../../adr/0015-tools-run-on-the-hosts-connector.md).
- **GEM-REC-ONTO-26 — design differs (protocol revision). Keep MCP revisions explicit.** The report cites 2026-07-28; DMW documents 2025-11-25/2025-06-18. **Suggestion:** Keep current endpoint semantics until reviewed migration; test negotiation/metadata, schemas and result shapes per supported revision. [Design reference](../../../components/mcp-endpoint.md).
- **GEM-REC-ONTO-27 — new idea not yet covered. Treat repairs as experiments.** OG-NSD shows that more repair and more CQ passes can accompany worse structure. **Suggestion:** Keep failed/budget-exhausted proposals reviewable and measure quality after each repair; do not promise four-round success. [Design reference](../../../components/processes.md).
- **GEM-REC-ONTO-28 — agrees with the design. Keep changes advisory.** Johannes owns modelling decisions and accepts ADRs; original reports remain evidence. **Suggestion:** Use these findings for a separate synthesis/proposal and make no automatic component-spec or architecture changes. [Design reference](../../../sources/johannes-intent-2026-10-20.md).

### Synthesis handoff

Carry forward these material new implications:

1. Keep **RIGOR v1 (LIT-197)** and **v2 (LIT-252)** separate. MiniLM/k=3 is supported by v2. It is not an invented feature, and it is not evidence of the proposed CPU bound.
2. Keep the Open Ontologies ablation as a limited author-reported result. Preserve the raw-file methodology, unequal reasoning profiles, original OntoAxiom count/metadata conflict, and later parity promotion.
3. Reject one-to-one assignment as a default mention-to-class rule. Retain it only for a separately specified alignment task.
4. Add explicit vocabulary-role and target-coverage diagnostics to any validation proposal. Separate semantic results and execution failures.
5. Treat repair policy as an evaluation variable. More repairs, larger graphs and higher competency-query coverage do not guarantee better modelling.
6. Preserve v1 sentence-transformers first, local derived data, exact evidence logs and capability-driven configuration. ONNX/Rust/WASM options remain reviewed proposals.
7. Keep protocol versions explicit. MCP 2026-07-28 is real; DMW’s documented endpoint targets earlier revisions and requires a reviewed compatibility/migration decision.
8. Treat every DMW numeric target as an experiment proposal. The source/claim/URL denominators above are the audit completion boundary, not a claim that inaccessible or discovery-only literature was read.

Only this audit file was written. Captured reports, the six original literature audits, index, implications, metadata, wiki and specifications were not edited. No container, image, dataset download or build output was created. Reclaimed scratch space: **0 bytes**.

