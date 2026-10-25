# RG embedding evaluation: phase 1

Date: 2026-10-20. Local experiment on Kraris-GPTler. No production change, commit, push, paid API, API key, or full-corpus encoding. Historical public RG text only.

## Verdict

Do not adopt a new default from this pilot alone. The production encoder retrieves related formulae, but its index is not validated for all proposed v2 uses. Its 128-token limit, preprocessing errors, and unnormalised averaging are material weaknesses. E5-instruct and BGE-M3 merit full-corpus comparison. Qwen0.6B provides an architecture control but has a CPU latency cost. Keep lexical retrieval: it wins several literal anchor checks. Treat similarity as candidate generation, never proof of entity or record equivalence.

The strongest task-specific evidence is the team's ten expert-annotated subentries. They link entries to ontology labels, not to similar entries. Their results below therefore take precedence for **entry-to-term retrieval**, but cannot settle **few-shot entry selection**. The blinded human sheet remains blank.

## What would count as working?

| Use | Necessary evidence | What this pilot cannot establish |
|---|---|---|
| Few-shot examples | Better annotation quality with a fixed model, prompt, ontology and eligible accepted examples; diverse, correctly annotated examples | Similar names, diocese or wording do not establish useful annotation transfer. No accepted annotation pool or downstream NER experiment was used. |
| Expert search | Domain-reviewed relevance for Latin, German and cross-language questions; lexical and semantic baselines; long-text coverage | Corpus neighbours are not representative user questions. Five German probes have no expert relevance labels. |
| Equivalence | High precision on domain-confirmed same/different persons, benefices, terms and assertions, including hard negatives | An identical name can denote different people. Shared formulae do not imply equivalent assertions. No universal score threshold follows. |
| Subsets | Eligibility applied before top-k, exact reference rankings, correct self-exclusion; relevance evaluated within representative scopes | Post-filtering a global top-five can return too few results. Small-scope success does not establish corpus-wide relevance. |

## Expert controls: strongest available labelled signal

The source is read only through Git objects from `legacy/deps/Ontology-Development`, not by switching its checkout. The workbook has one sheet, six columns and ten data rows. The YAML is the text export of that workbook. It contains `entry_id`, `subentry_id`, `Header`, `Sublemma`, `Ontologie Klassen` and expert notes. Repeated labels within a row are deduplicated for retrieval: the resulting 142 positive entry-label relationships cover 61 distinct strings.

The examples are RG 1/1, 2/1, 3/1421, 4/1, 5/1, 6/20, 7/1077, 8/172, 9/145 and 9/5650. Every subentry ID is 1. Four entries are the first record of their volume; none is from RG 10. This is a selected demonstration/control set, not a random benchmark. Its notes explicitly say that sex, marital status and ecclesiastical status are often inferred without corresponding strings. The accompanying manual annotation document demonstrates RG V/1 with implicit roles and classifications.

Git history dates the workbook addition to 2026-01-26 (`9d1db23`, contributor handle `markur4`). This identifies the committer, **not proof of who annotated or adjudicated each row**. The inspected files provide no row-level annotator identities, selection protocol, inter-annotator agreement, or exhaustive-negative protocol. The YAML export was added on 2026-02-26 (`38169ed`). The 2026-04-17 rename (`cbdfc01`) explicitly says no file content changed. The converter and workflow document Excel as the edited source and YAML as a generated review export. The inspected v1 `embed_eval.py` does not consume this resource: it uses random IDs and average similarity instead.
Frozen control source: `1390cd82eb4e954e34b34f54a93c7def9cd716aa`. For the wider candidate vocabulary, use the ontology at the workbook's original commit `9d1db239bfb0328044b562a9e996d645625d63d9` rather than silently pairing old controls with today's renamed ontology. That ontology supplies 721 distinct class-label strings. Add the five expert target strings absent from its class-label set: `Arch. Vat. Arm. XXXI vol. 36`, `Geldsumme`, `Ort`, `Person`, `Währung`. Collapse only mechanically identical underscore/space spellings. This produces **725 candidate labels**. No synonym guessing, definitions, RG trigger strings or example passages enter the candidate texts.

The derived task is **header plus the annotated subentry → German ontology label**. Candidate text is its label with underscores replaced by spaces. Instruction encoders receive a fixed task-specific instruction, separate from the few-shot instruction. This is a deliberately plain label-only test, not the richer term-card representation v2 may eventually use. It avoids examples leaking answers, but may understate models that need definitions. Some expert targets are inferred types or source categories, so nearest-neighbour retrieval alone is not a complete annotation system.

Recall@k is the fraction of that entry's known labels in the first k results, macro-averaged across ten entries. MRR is reciprocal rank of the **first** known relevant label; it does not measure recovery of every required class. Intervals are percentile bootstrap intervals with 1,000 resamples of the ten entries, not of the 142 correlated pairs. With only ten selected entries these intervals are unstable and do not establish generalisation across RG.

### Wider historical ontology vocabulary: primary expert result

| Encoder / text | Recall@5, 95% interval | Recall@10, 95% interval | Recall@20, 95% interval | MRR, 95% interval |
|---|---:|---:|---:|---:|
| Production multilingual MPNet / raw | 1.6% [0.0, 3.8] | 3.1% [0.0, 7.2] | 4.5% [0.7, 8.8] | 0.149 [0.029, 0.352] |
| Production multilingual MPNet / expanded | 0.9% [0.0, 2.7] | 3.3% [0.0, 7.0] | 4.6% [0.7, 9.1] | 0.147 [0.030, 0.346] |
| BGE-M3 / raw | 1.3% [0.0, 2.7] | 2.0% [0.0, 4.1] | 3.7% [0.9, 7.0] | 0.087 [0.033, 0.152] |
| BGE-M3 / expanded | 3.1% [0.7, 5.7] | 5.9% [3.2, 8.6] | 5.9% [3.2, 8.6] | 0.276 [0.125, 0.474] |
| E5-large-instruct / raw | 4.6% [0.8, 9.8] | 6.1% [1.8, 11.2] | 6.8% [2.3, 11.8] | 0.277 [0.066, 0.525] |
| E5-large-instruct / expanded | 3.9% [0.8, 8.4] | 4.6% [0.8, 9.8] | 8.3% [2.5, 14.7] | 0.325 [0.116, 0.614] |
| Qwen3-Embedding-0.6B / raw | 1.7% [0.0, 4.1] | 2.4% [0.0, 4.9] | 3.9% [0.8, 7.0] | 0.244 [0.042, 0.525] |
| Qwen3-Embedding-0.6B / expanded | 0.9% [0.0, 2.7] | 2.9% [0.8, 5.2] | 6.1% [3.8, 8.0] | 0.170 [0.059, 0.362] |

### Restricted 61-label vocabulary: sensitivity check

This vocabulary includes only labels used as positives somewhere in the controls. It is easier and selection-biased. Under a random ranking its expected Recall@10 is 10/61 = 16.4%, compared with about 1.4% in the wider vocabulary. This distinction matters more than a model's average cosine score.

| Encoder / expanded text | Recall@5 | Recall@10 | Recall@20 | MRR |
|---|---:|---:|---:|---:|
| Production multilingual MPNet | 9.2% [5.3, 12.9] | 19.7% [16.8, 22.4] | 35.5% [31.5, 39.0] | 0.580 [0.353, 0.817] |
| BGE-M3 | 12.2% [8.9, 15.6] | 28.4% [22.7, 35.0] | 52.7% [42.9, 62.2] | 0.833 [0.667, 1.000] |
| E5-large-instruct | 9.0% [3.0, 15.2] | 19.6% [11.9, 27.3] | 40.1% [32.2, 48.1] | 0.425 [0.217, 0.671] |
| Qwen3-Embedding-0.6B | 11.8% [7.5, 16.6] | 19.5% [14.4, 23.6] | 31.1% [24.0, 37.7] | 0.817 [0.633, 1.000] |

The detailed expert artifacts retain every entry's positive ranks, top ten and Recall@1/5/10/20. Do not treat MRR near one as successful ontology coverage: retrieving a broad label early while missing most specific labels is possible. Unlabelled additional relevant classes are not established negatives. This resource is stronger than string proxies for its intended annotation associations, but does not supply an entry-to-entry gold set or an equivalence benchmark.

For example, expanded RG 1/1 mentions carrying papal letters. Production ranks `Papst` first and `Päpstliche_Littera` ninth, yet puts `Person` at 654 and several implicit status labels near the bottom. E5 puts `Papst` and `Päpstliche_Littera` first and second, but still misses most required labels. BGE's first expert-positive is at rank 21 for this query despite its better average across entries. Neither a plausible neighbour nor MRR alone establishes annotation coverage. BGE's restricted-vocabulary Recall@10 is about 28%, but its wider-vocabulary result is about 6%; vocabulary design materially changes the apparent result.

## Corpus and sample
The ten JSON exports contain 72,070 records and 152,609 nonempty subentries. There are 624 repeated normalized-header groups, 539 spanning volumes. Example: `Albertus dux Austrie` occurs in RG 1, 2, 3, 4 and 6. These are candidate links, not verified person identity. The crude editorial marker detector finds 94 records with `siehe`, `vgl` or directional `s. o./u.` markers. It misses Latin `v.` references and does not resolve targets. No cross-reference accuracy claim is made.

The exports contain 5,701 header-only records, 5,610 in RG 10, and 568 nonnumeric keys including appendix forms. These are source-format facts, not proof that the deployed MongoDB index omitted them: server preprocessing and the server index were unavailable. The historical Python loop requires subentries and integer vector IDs, so import mapping and coverage need verification. The sample includes 279 header-only records and 27 nonnumeric keys. Whole-record experiments keep them; historical aggregation diagnostics exclude header-only records.

Seed 20261020 selects **5,000 records**: 500 per volume, with 100 sampled from each of five within-volume character-length bands. All models see the same ordered sample. This deliberately overweights smaller volumes and gives coverage of length bands; aggregate results are unweighted sample statistics, not population estimates. Exact source hashes and the sample are retained locally. Expert controls remain separate and are not forced into this random sample.

## Model-independent structural signals

Three raw-text anchors define weak positives: an exact normalized petitioner-prefix string of at least three words; a token preceding `dioc`; and an exact short phrase following `eccl.`. No embedding model supplies labels. These detectors are intentionally conservative in spelling but not in historical identity. They miss variants and may conflate people, churches, saints and formulae. The church detector is **not a verified benefice linker**. A shared diocese is especially broad. Precision should not be inferred from these hit rates.

Hit@5 asks whether at least one known anchor-positive appears in the top five, excluding the query. Queries without another anchor-positive are excluded. Only ten queries have repeated name anchors (eight have a cross-volume positive), versus 3,914 for diocese and 1,360 for church phrases. The name signal is too small for a meaningful model ranking. Bootstrap intervals below resample queries; shared labels and records make them optimistic. A future cluster bootstrap should resample linked entities or query families. Results are **proxies**, not gold relevance or downstream NER accuracy.

| Retrieval method | Name anchor Hit@5 | Diocese anchor Hit@5 | Church phrase Hit@5 |
|---|---:|---:|---:|
| Production multilingual MPNet | 60.0% [30.0, 90.0] | 77.9% [76.6, 79.2] | 28.2% [25.7, 30.7] |
| BGE-M3 | 60.0% [30.0, 90.0] | 84.7% [83.5, 85.9] | 51.5% [48.8, 54.2] |
| E5-large-instruct | 60.0% [30.0, 90.0] | 89.9% [89.0, 90.8] | 55.0% [52.1, 57.6] |
| Qwen3-Embedding-0.6B | 60.0% [30.0, 90.0] | 86.8% [85.7, 87.9] | 50.4% [47.7, 53.2] |
| Character TF-IDF | 30.0% [0.0, 60.0] | 89.3% [88.3, 90.3] | 70.7% [68.2, 73.1] |
| Random five | 0.0% [0.0, 0.0] | 28.4% [27.0, 29.7] | 3.5% [2.5, 4.5] |

Character TF-IDF uses word-boundary character 3–5 grams, min_df=2 and at most 100,000 features, with exact cosine ranking. It is a lexical control, not BM25 or v2's final full-text search. It has an expected advantage on exact string-defined positives. Its strong performance is evidence that a dense-only expert search would discard useful literal signals, not proof it understands Latin better.

## Production setup: three separate issues

### Abbreviation expansion can change meaning

The unchanged packaged table has identity `rg-abbreviations/1`, SHA-256 `c9dbf88f92ee47729982ffeeee8ecfb8ca5bfc4fd4efc4448b0090f404ea6737`. The package's expansion implementation is reused, not rewritten. The table contains `et.` → `etas`; the algorithm removes full stops before matching. Consequently the raw conjunction in `can. et preb.` becomes `can. etas preb.`. This is visible in RG `10602766`, not merely in a synthetic test. It also resolves `Cur.` in a diocesan context to `curia ohne Zusatz: Romana curia`, and inserts explanations such as `(Plural)` and `(als Ablativus absolutus)`. These are problematic inputs to a semantic encoder. Compatibility with v1 is not evidence of philological correctness.
In this sample 2706 raw records contain the word `et`; 2920 expanded records contain `etas`, and 1579 contain one of the inspected editorial gloss markers. These counts do not attribute every `etas` to one rule or prove every expansion wrong. They establish that the issue is not isolated.

For whole-record production-model indexes, expansion minus raw Hit@5 is -3.2% [-4.3, -1.9] for dioceses and -5.9% [-8.0, -3.8] for church strings (paired bootstrap; units are percentage points). Mean top-five set overlap between raw and expanded indexes is 39.4% [38.8, 40.0]. The exact-anchor test rewards raw spellings, so these differences alone cannot prove semantic harm. Read them together with the concrete corruption and expert raw/expanded results. Keep the legacy table frozen for reproduction; propose a separately versioned correction and re-review it before making a new production index.

### Truncation is real

| Encoder | Saved maximum | Pilot cap | Expanded whole records exceeding cap / 5,000 | Median / 99th-percentile token length |
|---|---:|---:|---:|---:|
| Production multilingual MPNet | 128 | 128 | 1,743 (34.86%) | 90 / 1342 |
| BGE-M3 | 8,192 | 1,024 | 99 (1.98%) | 90 / 1342 |
| E5-large-instruct | 512 | 512 | 291 (5.82%) | 90 / 1342 |
| Qwen3-Embedding-0.6B | 32,768 | 1,024 | 138 (2.76%) | 110 / 1631 |

The historical representation is different: normalize each header-plus-subentry vector, then average them for retrieval. On 4,721 sampled records with subentries, **2,631/9,921 header-plus-subentry units (26.5%) exceed 128 tokens**. Its 99th-percentile length is 397 tokens. Head-only text also exceeds 128 tokens in 193 sampled records. Long records cannot be rescued just by choosing the head. The current component's newer generic transformer flow uses a 512-token cap; it is not automatically the historical sentence-transformers pipeline. Do not conflate the two.

The BGE and Qwen pilot caps intentionally stop at 1,024, below their advertised maxima. Their full-context quality has not been measured. Prompt tokens consume part of instruction models' windows; the text-only over-cap counts are therefore lower bounds for their prompted queries. Compare native configurations for deployment and a common cap as a separate model-only ablation in phase 2. Do not attribute every model gain to training when context coverage also changed.

### Averages and scores

`legacy/pipelines/NER/src/ner/scripts/example_retrieval.py` constructs a temporary eligible-example FAISS `IndexFlatIP`, averages each entry's normalized subentry vectors, and does not normalize the averages. Its scores are inner products of means, not cosine between those means. Candidate norm can affect ranking; the query norm alone cannot change a fixed query's ordering.

On the valid-subentry sample, normalizing the mean changes the top hit for **35.1%** of queries. This is ranking sensitivity, not proof that the corrected ranking improves annotation. Keep both variants in phase 2. Server index weights/revisions were unavailable, so this is a local reconstruction of the inspected historical code, not bitwise validation against deployed vectors.

## Diagnostics, robustness and subsets

All main pilot vectors are L2-normalized in float32 after GPU fp16 encoding, and ranked by exact CPU FAISS inner product. Self-hits are removed. Asymmetric models use a fixed English retrieval instruction only for queries; documents have no instruction. No learned reranker or LLM judge participates.

| Encoder | Median top-one score | Median random score | Mean top-one minus random | Top 1% of records' share of top-five hits | Maximum appearances |
|---|---:|---:|---:|---:|---:|
| Production multilingual MPNet | 0.844 | 0.650 | 0.200 | 9.62% | 107 |
| BGE-M3 | 0.722 | 0.521 | 0.206 | 7.80% | 83 |
| E5-large-instruct | 0.914 | 0.861 | 0.053 | 19.74% | 580 |
| Qwen3-Embedding-0.6B | 0.607 | 0.399 | 0.211 | 18.68% | 274 |

Random pairs already receive appreciable scores. The distributions overlap, and scores are model-specific ranking quantities, not probabilities. The largest raw cosine is not the best model. Hubness may reflect genuine recurring formulae or embedding collapse; neither its presence nor its reduction proves relevance. The artifacts retain score quantiles, top-one/top-two gaps and named hub records for inspection. No equivalence cutoff is calibrated without verified positive and hard-negative pairs.

Robustness probes use the same fixed 200 queries against each model's expanded index. Top-five overlap with the full-expanded-query ranking is shown below. Raw queries deliberately mismatch expanded documents; the production raw-index ablation above is the matched comparison. Reidentifying the query itself is logged separately and is not counted as retrieval relevance.

| Encoder | Raw query overlap | Header-only overlap | Last-subentry-only overlap |
|---|---:|---:|---:|
| Production multilingual MPNet | 41.8% [38.2, 45.4] | 34.7% [29.9, 39.5] | 18.1% [14.2, 22.4] |
| BGE-M3 | 42.0% [38.5, 45.8] | 21.7% [17.6, 26.0] | 32.5% [27.9, 37.9] |
| E5-large-instruct | 49.0% [45.4, 52.5] | 32.9% [28.7, 36.9] | 28.6% [24.4, 33.5] |
| Qwen3-Embedding-0.6B | 57.5% [54.4, 60.5] | 36.4% [32.0, 40.4] | 24.3% [20.2, 28.7] |

The five additional German task probes concern a Mainz benefice, illegitimate birth dispensation, a Benedictine monastery, a parish-church dispute and a marriage dispensation. Their top-five texts are retained in each metrics artifact and included in the blinded sheet. They are hand-written probes without known relevance sets; no German recall figure is manufactured. The raw German-marker detector is contaminated by proper names and expansion inserts German glosses, so it cannot provide a defensible language-stratified accuracy estimate. Phase 2 needs historian-authored German questions and equivalent Latin questions.

For 200 queries, an eligible scope is the next RG volume (500 candidates). Searching that scope produces exactly five eligible hits. Searching globally and then filtering its top five retains on average:
Production multilingual MPNet 0.52/5, BGE-M3 0.53/5, E5-large-instruct 0.52/5, Qwen3-Embedding-0.6B 0.42/5. This is a correctness diagnostic for scope handling, not model relevance. Use eligibility before top-k, as the historical annotated-example mini-index does.

## Five concrete searches

These five queries are purposive diagnostics, not a new gold set. Scores are comparable within each ranking only. Text is expanded using the unchanged table, including its known errors. Snippets below show at most 190 characters; the complete texts and ranks remain in local artifacts. The following comments are a limited research sanity check, **not Johannes's blinded ratings**.

### Query `10602766`

> Johannes de Curia  magister art. de prov. si neutri de can. etas preb. ecclesia sancti (Plural) apostoli (Plural) Coloniensis (8 marca argenti), sup. quibus vac. per obitum  Gobelini Schatzafel  litig. contra  Petrum Gladbach  cler., non obstante/obstantibus (als Ablativus absolutus) capella s. Georgii in  Uwergen  Coloniensis diocesis (2) 6. aprilis 1448 S 427 51rs.

Name collision and curia formulae: production confuses Johannes de Curia with Johannes in Curia and other curial clerics. Qwen surfaces the short same-name reference 10101861, but a name match does not establish identity. BGE/E5 mostly return Cologne provision or litigation formulae, which might aid annotation without being the same person.

| Model | Rank | Hit ID | Score | Expanded snippet |
|---|---:|---|---:|---|
| Production multilingual MPNet | 1 | `10407073` | 0.8796 | Johannes in Curia   cler. Maguntinensis de prov. si neutri de can. etas preb. ecclesia b. Marie ad Gradus Maguntinensis vac. per obitum Degenhardi de Wilre sup. qua litig. contra Nicolaum de… |
| Production multilingual MPNet | 2 | `10701390` | 0.8759 | Johannes Crull de Dorsten  cler. Coloniensis diocesis in curia ohne Zusatz: Romana curia presens, nullum benef. obtinere de vicaria ad altare s. Dionisii in collegiata ecclesia s. Gereonis C… |
| Production multilingual MPNet | 3 | `11009555` | 0.8743 | Stephanus Rive cler. Coloniensis diocesis pres. in curia ohne Zusatz: Romana curia nullum benef. obtinere qui vig. gr. expect. in forma paup. perpetuus capellania ad altare s. Crucis in eccl… |
| Production multilingual MPNet | 4 | `10902817` | 0.8721 | Johannes Cloestermann paup. cler. Coloniensis diocesis pres. in curia ohne Zusatz: Romana curia m. exsequendi gr. expect. de benef. ad coll. dec. etas capit. ecclesia s. Cuniberti Coloniensi… |
| Production multilingual MPNet | 5 | `11006108` | 0.8673 | Johannes de Papis cler. Coloniensis diocesis antiquus curialis qui vig. gr. expect. de 2. benef. (etiamsi can.) ad coll. prepositus, decanus etas canonici ecclesia s. Gereonis Coloniensis et… |
| BGE-M3 | 1 | `10701821` | 0.7136 | Johannes Scuppen  cler. Leodiensis diocesis de par. ecclesia de Hasselt Coloniensis diocesis (4 marca argenti) vac. per obitum Johannis de Herdinghen, non obstante/obstantibus (als Ablativus… |
| BGE-M3 | 2 | `10603809` | 0.6830 | Johannes Wittekogel(e)  presbiter Coloniensis diocesis de surr. in iure  Lubberti Beckermecker  cler. monasterium diocesis, contra quem etas contra  Gobelinum Hocker  cler. Coloniensis litig… |
| BGE-M3 | 3 | `10701484` | 0.6812 | Johannes Gheilen de Dottinghem  magister in art. prov. de can. etas preb. ecclesia sancti (Plural) apostoli (Plural) Coloniensis (4 marca argenti) vac. p. resign. Hermanni Dunsdorp (p. magis… |
| BGE-M3 | 4 | `11005124` | 0.6809 | Johannes de Essendia cler. Coloniensis diocesis qui ad capellania ad altare 〈s. c. capella〉 sancti (Plural) Nicolai, Sergii etas Bachi op.(p.)idum Rijnporten (Kynportzen) Coloniensis diocesi… |
| BGE-M3 | 5 | `10400079` | 0.6799 | Alardus de Gelria   cler. Coloniensis magister in art. de can. etas preb. ecclesia s. Cassii Bunnen. Coloniensis diocesis vac. per obitum Wilhelmi Kulschen 16 dec. 1417 S 108 4r. de conf. ca… |
| E5-large-instruct | 1 | `10802981` | 0.9262 | Johannes Gustencler. Coloniensis diocesis litig. in curia ohne Zusatz: Romana curia contra Segerum Tiscz cler. in curia ohne Zusatz: Romana curia defunctum etas Franckonem Rummelskirgen cler… |
| E5-large-instruct | 2 | `10802473` | 0.9244 | Johannes Aurep(p) (de Anholt)cler. monasterium diocesis de vicaria s. Barbare in ecclesia s. Cuniberti Coloniensis (4 marca argenti) vac. per obitum Godfridi de Rathingen, non obstante/obsta… |
| E5-large-instruct | 3 | `10602133` | 0.9205 | Hermannus de Archa  cler. Coloniensis diocesis etas  Johannes de Emerode  presbiter Coloniensis diocesis ac  Wynandus Betzeler  cler. Coloniensis diocesis fam. pape motu proprio de extinctio… |
| E5-large-instruct | 4 | `10604018` | 0.9197 | Ludovicus de Beyerkoven (Reyerkoven)  cler. Coloniensis de par. ecclesia de  Curighen  Leodiensis diocesis (8 marca argenti) vac. per obitum  Henrici de Castro , quam  Sigismondus Rostock  c… |
| E5-large-instruct | 5 | `10701484` | 0.9192 | Johannes Gheilen de Dottinghem  magister in art. prov. de can. etas preb. ecclesia sancti (Plural) apostoli (Plural) Coloniensis (4 marca argenti) vac. p. resign. Hermanni Dunsdorp (p. magis… |
| Qwen3-Embedding-0.6B | 1 | `10407073` | 0.6321 | Johannes in Curia   cler. Maguntinensis de prov. si neutri de can. etas preb. ecclesia b. Marie ad Gradus Maguntinensis vac. per obitum Degenhardi de Wilre sup. qua litig. contra Nicolaum de… |
| Qwen3-Embedding-0.6B | 2 | `10802981` | 0.6181 | Johannes Gustencler. Coloniensis diocesis litig. in curia ohne Zusatz: Romana curia contra Segerum Tiscz cler. in curia ohne Zusatz: Romana curia defunctum etas Franckonem Rummelskirgen cler… |
| Qwen3-Embedding-0.6B | 3 | `10802473` | 0.6044 | Johannes Aurep(p) (de Anholt)cler. monasterium diocesis de vicaria s. Barbare in ecclesia s. Cuniberti Coloniensis (4 marca argenti) vac. per obitum Godfridi de Rathingen, non obstante/obsta… |
| Qwen3-Embedding-0.6B | 4 | `10101861` | 0.6038 | Johannes de Curia v. Walramus de Oitwilre.… |
| Qwen3-Embedding-0.6B | 5 | `10603809` | 0.6014 | Johannes Wittekogel(e)  presbiter Coloniensis diocesis de surr. in iure  Lubberti Beckermecker  cler. monasterium diocesis, contra quem etas contra  Gobelinum Hocker  cler. Coloniensis litig… |

### Query `10200296`

> im Aigen czu Aufhofen apud op.(p)idum Obernperig capella s. Leonardi Pataviensis diocesis indulg. 13 ianuarius 1400 L 73 216.

A German place-name fragment introduces a chapel of St Leonard in Passau diocese with an indulgence. BGE's Achleitten chapel of St Leonard is an especially plausible annotation analogue. Production's first hit is a cleric with an expectative benefice, showing that diocese agreement alone can hide a task mismatch. E5 and Qwen find chapel/indulgence material mixed with weaker matches.

| Model | Rank | Hit ID | Score | Expanded snippet |
|---|---:|---|---:|---|
| Production multilingual MPNet | 1 | `11006049` | 0.8473 | Johannes Oberndorffer cler. Pataviensis diocesis : gr. expect. s. d. 1. ianuarius 72 de 2. benef. ad coll. abbas etas conventus mon. in Neunburg ordo sancti Benedicti Augustensis diocesis et… |
| Production multilingual MPNet | 2 | `10509029` | 0.8367 | Waldkirchen Pataviensis diocesis par. ecclesia b. Marie in W:  de indulg. 28. ianuarius 1437 S 332 255v.… |
| Production multilingual MPNet | 3 | `10301963` | 0.8305 | Spitz par. ecclesia s. Mauritii Pataviensis diocesis:   de indulg. 27 ianuarius 1415 L 185 7.… |
| Production multilingual MPNet | 4 | `10402922` | 0.8174 | Franciscus Gerstenberg   can. ecclesia s. Georgii castri Aldenburg Nuemburgensis diocesis de par. ecclesia in Rochelitz Misnensis diocesis vac. per obitum Conradi Udelstete, non obstante/obs… |
| Production multilingual MPNet | 5 | `11000325` | 0.8171 | Andreas Fabri al. Rus cler. Herbipolensis diocesis : de benef. hosp. in Ebern Herbipolensis diocesis (4 marca argenti) vac. per obitum 9. mai. 75 S 720 10 r de par. ecclesia op.(p.)idum Eus … |
| BGE-M3 | 1 | `10200247` | 0.7850 | Achleitten (infra parochiam Chematen) capella s. Leonardi Pataviensis diocesis indulg. 13 november 1398 L 71 221.… |
| BGE-M3 | 2 | `10506097` | 0.7208 | Ipfht Pataviensis diocesis capella s. Johannis Baptista  supra I:  de indulg. 21. iulius 1438 S 349 292v.… |
| BGE-M3 | 3 | `10207444` | 0.7030 | Weirbergh par. ecclesia s. Chunegundis Pataviensis diocesis:  indulg. 20 februarius 1400 L 73 32v.… |
| BGE-M3 | 4 | `10300137` | 0.7008 | Salzeburgensis capella s. Andree:   de indulg. 3 augustus 1409 L 136 84v.… |
| BGE-M3 | 5 | `10507374` | 0.6906 | Obdach Salzeburgensis diocesis capella hosp. b. Marie in O:  de indulg. pro reparatione 21. aprilis 1446 S 411 121v, L 430 296rs.… |
| E5-large-instruct | 1 | `10506097` | 0.9002 | Ipfht Pataviensis diocesis capella s. Johannis Baptista  supra I:  de indulg. 21. iulius 1438 S 349 292v.… |
| E5-large-instruct | 2 | `10207571` | 0.8975 | Wynandus de Amb presbiter Coloniensis altare portatile 15 iulius 1394 L 34 217v. de loc. interd. 15 iulius 1394 L 34 238v. can. ecclesia s. Bartholomei Leodiensis cap. etas secretarius Wilhe… |
| E5-large-instruct | 3 | `10406025` | 0.8957 | Jacobus Oberndorffer (Obrendorffer)   can. ecclesia s. Stephani Viennensis Pataviensis diocesis de par. ecclesia s. Margarethe in Grillimperg d. diocesis vacaturus p. res. Petri Deckinger de… |
| E5-large-instruct | 4 | `10200247` | 0.8954 | Achleitten (infra parochiam Chematen) capella s. Leonardi Pataviensis diocesis indulg. 13 november 1398 L 71 221.… |
| E5-large-instruct | 5 | `10201158` | 0.8952 | Conradus Horlach rector capelle s. Johannis in Geilwing Herbipolensis diocesis prov. de par. ecclesia in Michelbach d. diocesis vac. p. res. Gotfridi de Laimbach, non obstante/obstantibus (a… |
| Qwen3-Embedding-0.6B | 1 | `10205307` | 0.6382 | Libera civitas op.(p)idum Pataviensis diocesis hosp. pauperum s. Marie extra muros:  indulg. 11 aprilis 1400 L 79 275.… |
| Qwen3-Embedding-0.6B | 2 | `10301859` | 0.5911 | Phaffenslag capella s. Wolfgangi Pataviensis diocesis:   conf. conc. non exped. Alex. V. de dato/data 11 mart. 10 de indulg. 25 mai. 1410 L 147 47.… |
| Qwen3-Embedding-0.6B | 3 | `10208693` | 0.5903 | Czwetla capella hosp. pauperum Pataviensis diocesis:  indulg. 16 mai. 1405 L 120 103v.… |
| Qwen3-Embedding-0.6B | 4 | `10506097` | 0.5799 | Ipfht Pataviensis diocesis capella s. Johannis Baptista  supra I:  de indulg. 21. iulius 1438 S 349 292v.… |
| Qwen3-Embedding-0.6B | 5 | `10207444` | 0.5713 | Weirbergh par. ecclesia s. Chunegundis Pataviensis diocesis:  indulg. 20 februarius 1400 L 73 32v.… |

### Query `10503702`

> Jacobus Petri de Traiecto 	 Jacobus Petri de Traiecto  litterarum apostolicarum abbreviator, cui sd 16. februarius 30 de can. etas preb. ecclesia b. Marie Traiectensis (16. marca argenti) vac. p. ingr. Ludolphi Schulte tamquam frater donati in domum ordo Cartusiensis prope Traiectensis prov. est; no can. etas preb. ecclesia s. Servatii Traiectensis Leodiensis diocesis, altare b. Marie in par. ecclesia in Zepp(er)en d. diocesis (20 marca argenti, quos obtinere), prov. de can. etas preb. ecclesia 

This is the longest sampled record, about 7,273 XLM-R tokens after expansion. Production's hits strongly repeat Jacobus/Traiectum from the beginning. Longer-cap models find broader benefice/provision material, but none sees the full text at the pilot cap. A plausible head match cannot establish coverage of later requests or events.

| Model | Rank | Hit ID | Score | Expanded snippet |
|---|---:|---|---:|---|
| Production multilingual MPNet | 1 | `10101607` | 0.8936 | Jacobus filius quondam Petri de Leyden  presbiter Traiectensis diocesis perpetuus vicarius ecclesia s. Petri Middelburgen. Traiectensis diocesis de benef. ad coll. cap. ecclesia Traiectensis… |
| Production multilingual MPNet | 2 | `10602403` | 0.8658 | Jacobus Schut  cler. Traiectensis diocesis de nova prov. de par. ecclesia in  Aelborch  Traiectensis diocesis (4 marca argenti), quam vac. per obitum  Petri Brekelhoven  acc. 15. october 145… |
| Production multilingual MPNet | 3 | `10602375` | 0.8442 | Jacobus Olardi  cler. Traiectensis diocesis baccalaureus in theologia supplic. decanus, capitulum etas singuli canonici ecclesia s. Petri op.(p.)idum  Middelburgen.  Traiectensis diocesis de… |
| Production multilingual MPNet | 4 | `10101547` | 0.8432 | Jacobus de Bocterina  cler. Traiectensis diocesis de benef. ad coll. cap. ecclesia s. Salvatoris Traiectensis S 45 104v.… |
| Production multilingual MPNet | 5 | `10203493` | 0.8257 | Jacobus de Ferteminera presbiter Salzeburgensis baccalaureus in decretum m. conf. par. ecclesia in Kumtelvelt Seccoviensis diocesis vac. per obitum Nicolai de Commentaw ei coll. ad pres. Ulr… |
| BGE-M3 | 1 | `10500584` | 0.7758 | Augustinus (Petri) de Lapide (de Steyn)  presbiter Traiectensis diocesis, magister in art. etas licentiatus in leges de surrog. ad iuris (usw.) Jacobi Petri litterarum apostolicarum abbrevia… |
| BGE-M3 | 2 | `11002939` | 0.7501 | Gisbertus Bindop cler. Traiectensis : de can. etas preb. ecclesia s. Petri Traiectensis (8 marca argenti) vac. p. resign. cler. Cameracen. diocesis d. 9nov[74] prov. fuit 1. augustus 75 S 72… |
| BGE-M3 | 3 | `10503689` | 0.7442 | Jacobus Nicolai  presbiter Traiectensis diocesis, magister in art. de commissio priv. Walteri de Boechout par. ecclesia Gouden. Traiectensis diocesis (25 marca argenti) ex eo quod p. collect… |
| BGE-M3 | 4 | `10601630` | 0.7440 | Godefridus de Waya  cubicularius etas fam. pape de nobilis gen. coll. c. decan. ac can. etas preb. ecclesia b. Marie Traiectensis (40 marca argenti) vac. per obitum  Nicolai Hen al. de Leodi… |
| BGE-M3 | 5 | `10700021` | 0.7400 | Adrianus de Hee  rector par. ecclesia de Waescapelle Tornacen. diocesis, lic. in decretum, script. etas fam. apostolicus transcriptio littere s. d. 14 iun. 47 deperditarum de prov. de can. s… |
| E5-large-instruct | 1 | `10700021` | 0.9263 | Adrianus de Hee  rector par. ecclesia de Waescapelle Tornacen. diocesis, lic. in decretum, script. etas fam. apostolicus transcriptio littere s. d. 14 iun. 47 deperditarum de prov. de can. s… |
| E5-large-instruct | 2 | `10601596` | 0.9247 | Goswinus de Gronlo  can. Traiectensis littere apostolicus litterarum apostolicarum abbreviator de par. ecclesia s. Hildegundis  Embricen  Traiectensis diocesis (24 marca argenti) vac. p. res… |
| E5-large-instruct | 3 | `10500584` | 0.9246 | Augustinus (Petri) de Lapide (de Steyn)  presbiter Traiectensis diocesis, magister in art. etas licentiatus in leges de surrog. ad iuris (usw.) Jacobi Petri litterarum apostolicarum abbrevia… |
| E5-large-instruct | 4 | `10700490` | 0.9237 | Euerhardus de Duthe prov. de s. Petri Traiectensis etas s. Plechelmi Aldensal. Traiectensis diocesis ecclesia can. sub expect. preb. 20 aprilis 1455 L 499 90v-92v. presbiter Osnaburgensis di… |
| E5-large-instruct | 5 | `11004285` | 0.9231 | Jacobus de Portvliet cler. Traiectensis diocesis in art. magister cui gr. expect. s. d. 1. ianuarius 72 conc. fuit: de prerogativa ad instar pape fam. descriptus 9. mai. 74 S 705 25 vs presb… |
| Qwen3-Embedding-0.6B | 1 | `10500584` | 0.7050 | Augustinus (Petri) de Lapide (de Steyn)  presbiter Traiectensis diocesis, magister in art. etas licentiatus in leges de surrog. ad iuris (usw.) Jacobi Petri litterarum apostolicarum abbrevia… |
| Qwen3-Embedding-0.6B | 2 | `10800961` | 0.6403 | Eberardus (Ever(h)ardus) de Duthe solvere annata 16 florenus auri de camera (florenus. vel duc.) can. etas preb. ecclesia s. Johannis Traiectensis 24. october 1458 Q 1123 19r, IE 440 12v., 4… |
| Qwen3-Embedding-0.6B | 3 | `10700490` | 0.6348 | Euerhardus de Duthe prov. de s. Petri Traiectensis etas s. Plechelmi Aldensal. Traiectensis diocesis ecclesia can. sub expect. preb. 20 aprilis 1455 L 499 90v-92v. presbiter Osnaburgensis di… |
| Qwen3-Embedding-0.6B | 4 | `10600317` | 0.6197 | Arnoldus de Merode  can. Leodiensis cubicularius pape de baro gen. coll. c. decan. ecclesia s. Servatii  Traiectensis  Leodiensis diocesis (15 marca argenti) vac. per obitum  Johannis de Nov… |
| Qwen3-Embedding-0.6B | 5 | `11002939` | 0.6144 | Gisbertus Bindop cler. Traiectensis : de can. etas preb. ecclesia s. Petri Traiectensis (8 marca argenti) vac. p. resign. cler. Cameracen. diocesis d. 9nov[74] prov. fuit 1. augustus 75 S 72… |

### Query `10900890`

> Conradus Seysinger cler. Herbipolensis diocesis Jacobi tit. s. Grisogoni presbiter cardinalis Papien. fam. qui litig. coram Antonio de Grassis auditor causarum sacri palatii apostolici contra Conradum Knerch cler. sup. can. etas preb. ecclesia s. Gumperti Onelspacen. Herbipolensis diocesis de prov. si neutri de eisdem (4 marca argenti) vac. p. resign. Johannis Wernitz 23. iun. 1467 S 614 292rss.

The query concerns litigation over a canonry/prebend. Hits often preserve Würzburg diocese or provisioning formulae while changing the litigants, office and transaction. Several look useful as annotation examples; none should be treated as an equivalent assertion from the displayed snippet.

| Model | Rank | Hit ID | Score | Expanded snippet |
|---|---:|---|---:|---|
| Production multilingual MPNet | 1 | `11002478` | 0.8469 | Georgius Kolb cler. Herbipolensis : de par. ecclesia in Etleben Herbipolensis diocesis (8 marca argenti) vac. per obitum 19. mai. 72 S 680 49 rs qui litig. contra Johannem Stol occupatorem s… |
| Production multilingual MPNet | 2 | `10800725` | 0.8437 | Conradus Manseltcler. Herbipolensis diocesis de m. priv. Bertoldum Borich par. ecclesia in Wittenhem propter resign. c. labe symonie in favorem Johannis Stiiber etas etiam par. ecclesia in G… |
| Production multilingual MPNet | 3 | `10501324` | 0.8380 | Conradus Wilhelmi  cler. Maguntinensis diocesis de commissio priv. Johannis Fabri presbiter d. diocesis altare sancti (Plural) Lamberti etas Laurentii in capella b. Marie in op.(p)idum Selge… |
| Production multilingual MPNet | 4 | `10600815` | 0.8370 | Conradus Lombach  presbiter Herbipolensis diocesis de nova prov. de par. ecclesia in  Luczenbrun  Herbipolensis diocesis (15 marca argenti), quam vac. p. res.  Wilhelmi Schencken de Limpurg … |
| Production multilingual MPNet | 5 | `10601051` | 0.8353 | Eberhardus Lucz  presbiter Herbipolensis diocesis de prov. si neutri de can. etas preb. ecclesia s. Severi  Bopardien  Treverensis diocesis (4 marca argenti), sup. quibus litig. contra  Herm… |
| BGE-M3 | 1 | `10903093` | 0.7144 | Johannes Girardi de Fladungen cler. Herbipolensis diocesis c. quo sup. defectus natalis (defectus.) (sancti (Plural)) disp. fuit de sc primissaria par. ecclesia in Hasfurt Herbipolensis dioc… |
| BGE-M3 | 2 | `10800725` | 0.7117 | Conradus Manseltcler. Herbipolensis diocesis de m. priv. Bertoldum Borich par. ecclesia in Wittenhem propter resign. c. labe symonie in favorem Johannis Stiiber etas etiam par. ecclesia in G… |
| BGE-M3 | 3 | `10600749` | 0.7059 | Conradus de Kere lectio bulle februarius 1449 Turonensis 7 8v. can. ecclesia Herbipolensis: de surr. in iure  Johannis Keller  lic. in decretum res., contra quem litig. sup. par. ecclesia in… |
| BGE-M3 | 4 | `10600891` | 0.7053 | Conradus Wymbach  presbiter coll. c. par. ecclesia in  Lutzenbrun  (15 marca argenti), ad quam vac. p. res.  Wilhelmi Scenken  cler. de nobilis gen. in manibus  Alberti  prepositus ecclesia … |
| BGE-M3 | 5 | `10700849` | 0.6978 | Henningus Peyne  cler. Zwerinensis diocesis de nova prov. de par. ecclesia op.(p.)idum Tribuczeß d. diocesis (5 marca argenti) vac. per obitum Conradi Reper sive p. resign. Alberti Caleken 2… |
| E5-large-instruct | 1 | `10902417` | 0.9286 | Jacobus Doleatoris presbiter Herbipolensis diocesis de perpetuus vicaria ad altare s. Johannis evangelista in ecclesia Herbipolensis (4 marca argenti) vac. p. contractum matrim. p. Kilianum … |
| E5-large-instruct | 2 | `10900799` | 0.9267 | Conradus Geyckner (Genckner) cler. Herbipolensis diocesis supplic. Friderico RI gr. expect. de 2 benef. ad coll. episcopus, prepositus, decanus etas canonici Herbipolensis etas episcopus, pr… |
| E5-large-instruct | 3 | `10802558` | 0.9248 | Johannes Brenne (Byenire, Prenn)cler. Herbipolensis diocesis de approb. priv. Henrici Struß al. Lemli licentiatus in decretum qui resign. ex causa perm. perpetuus capellania ad altare s. Cru… |
| E5-large-instruct | 4 | `10800725` | 0.9212 | Conradus Manseltcler. Herbipolensis diocesis de m. priv. Bertoldum Borich par. ecclesia in Wittenhem propter resign. c. labe symonie in favorem Johannis Stiiber etas etiam par. ecclesia in G… |
| E5-large-instruct | 5 | `10506016` | 0.9209 | Johannes Wyner  cler. Herbipolensis diocesis de surrog. ad iuris (usw.) quondam Martini Grass cler. in can. etas preb. ecclesia Novimonasterii Herbipolensis (8 marca argenti) sup. quibus lit… |
| Qwen3-Embedding-0.6B | 1 | `11002478` | 0.6207 | Georgius Kolb cler. Herbipolensis : de par. ecclesia in Etleben Herbipolensis diocesis (8 marca argenti) vac. per obitum 19. mai. 72 S 680 49 rs qui litig. contra Johannem Stol occupatorem s… |
| Qwen3-Embedding-0.6B | 2 | `11008555` | 0.6178 | Pancratius Motschidler cler. Bambergensis diocesis : de vicaria in ecclesia Maguntinensis (4 marca argenti puri) vac. per obitum 3. augustus 80 S 796 100 v de perpetuus vicaria in ecclesia s… |
| Qwen3-Embedding-0.6B | 3 | `10900799` | 0.6167 | Conradus Geyckner (Genckner) cler. Herbipolensis diocesis supplic. Friderico RI gr. expect. de 2 benef. ad coll. episcopus, prepositus, decanus etas canonici Herbipolensis etas episcopus, pr… |
| Qwen3-Embedding-0.6B | 4 | `10903093` | 0.6096 | Johannes Girardi de Fladungen cler. Herbipolensis diocesis c. quo sup. defectus natalis (defectus.) (sancti (Plural)) disp. fuit de sc primissaria par. ecclesia in Hasfurt Herbipolensis dioc… |
| Qwen3-Embedding-0.6B | 5 | `10700552` | 0.6043 | Engelbertus Spiiker  rector capella s. Margarete infra lim. parochia par. ecclesia b. Marie in Pasculo Coloniensis de par. ecclesia in Nederliinach Herbipolensis diocesis (10 marca argenti) … |

### Query `10600370`

> Baldewinus de Randen  cler. Traiectensis diocesis magister art. de par. ecclesia b. Marie op.(p.)idum  Davantrien  Traiectensis diocesis (6 marca argenti) vac. per obitum  Wilhelmi Kevekamp de Lochem  non obstante/obstantibus (als Ablativus absolutus) par. ecclesia de  Helenderii  d. diocesis (4) 16. ianuarius 1449 S 432 272v. presbiter Traiectensis diocesis: de surr. in iure quondam  Petri Tinctoris  cler. littere apostolicus litterarum apostolicarum abbreviator, contra quem litig. sup. vicaria

The cross-volume Baldewinus de Randen match 10900378 is visible across models, at different ranks. Matching name, diocese and academic status makes it a strong human-review candidate. Other hits share benefice and place formulae. This is still not an automatically established same-person link.

| Model | Rank | Hit ID | Score | Expanded snippet |
|---|---:|---|---:|---|
| Production multilingual MPNet | 1 | `10900378` | 0.9085 | Baldewinus de Randen presbiter Traiectensis diocesis magister in art. de can. etas preb. ecclesia s. Lebuini Daventrien. Traiectensis diocesis (10 map ) vac. po Goswini de Velmede Hugonis ca… |
| Production multilingual MPNet | 2 | `10605756` | 0.8547 | Wernerus Baldewini  cler. Maguntinensis diocesis lic. in decretum de nova prov. de vicaria ad altare corpus Cristi in par. ecclesia in  Tenstete  Maguntinensis diocesis (4 marca argenti), qu… |
| Production multilingual MPNet | 3 | `10605371` | 0.8493 | Theodericus Kistenmaker  magister art. cler. Traiectensis diocesis etas  Gherardus Breetbile  cler. Traiectensis diocesis fam.  Laurentii episcopus Tiburtin. supplic. d. episcopus de preroga… |
| Production multilingual MPNet | 4 | `10201400` | 0.8431 | Daventria op.(p)idum Traiectensis diocesis:  de erigenda domo pro quattuor presbiter 16 mai. 1396 E 166v. op.(p)idum Traiectensis diocesis:   de interd. loc. 7 mai. 1399 R 241v. ecclesia s. … |
| Production multilingual MPNet | 5 | `11005599` | 0.8406 | Johannes Honsteyn prov. de can. Traiectensis diocesis vac. per obitum 76/77 I 333 330 r can. ecclesia s. Petri Middelburgen. Traiectensis diocesis : obligatio super annata can. etas preb. d.… |
| BGE-M3 | 1 | `10603364` | 0.7797 | Johannes Petri de Bolswerdia al. Vrese  cler. Traiectensis diocesis not. palatium apostolicus de prerogativa ad instar fam. pape in assec. gr. expect. de d. 14. iun. 47 de can. sub expect. p… |
| BGE-M3 | 2 | `10900378` | 0.7752 | Baldewinus de Randen presbiter Traiectensis diocesis magister in art. de can. etas preb. ecclesia s. Lebuini Daventrien. Traiectensis diocesis (10 map ) vac. po Goswini de Velmede Hugonis ca… |
| BGE-M3 | 3 | `10702831` | 0.7638 | Waltardus de Oesterhout  presbiter Traiectensis diocesis ac Giisberti de Brederade prepositus etas archidiac. ecclesia Traiectensis secretarius qui (orta discordia inter David episcopus Trai… |
| BGE-M3 | 4 | `11002939` | 0.7636 | Gisbertus Bindop cler. Traiectensis : de can. etas preb. ecclesia s. Petri Traiectensis (8 marca argenti) vac. p. resign. cler. Cameracen. diocesis d. 9nov[74] prov. fuit 1. augustus 75 S 72… |
| BGE-M3 | 5 | `10702750` | 0.7483 | Thomas Henrici  cler. Traiectensis diocesis de perpetuus vicaria ad altare s. Barbare in collegiata ecclesia s. Petri Lovanien. Leodiensis diocesis (3 marca argenti) vac. per obitum Johannis… |
| E5-large-instruct | 1 | `10900378` | 0.9478 | Baldewinus de Randen presbiter Traiectensis diocesis magister in art. de can. etas preb. ecclesia s. Lebuini Daventrien. Traiectensis diocesis (10 map ) vac. po Goswini de Velmede Hugonis ca… |
| E5-large-instruct | 2 | `10700062` | 0.9350 | Albertus Rode  presbiter Traiectensis diocesis de nova prov. de par. ecclesia in Northorne monasterium diocesis (4 marca argenti puri) vac. per obitum Bernardi Visscher vel per obitum Johann… |
| E5-large-instruct | 3 | `10500533` | 0.9330 | Arnoldus Petri  cler. Traiectensis diocesis de altera portione par. ecclesia Ecclesie Nove de Duvelandia (Duvelanda, Dwlendie) Traiectensis diocesis (11 marca argenti) vac. p. resign. Michae… |
| E5-large-instruct | 4 | `10605372` | 0.9321 | Theodericus de Clivis  cler. Traiectensis diocesis de prov. si neutri de can. etas preb. ecclesia s. Salvatoris Traiectensis (16 marca argenti), sup. quibus vac. per obitum  Gerardi Zelinghe… |
| E5-large-instruct | 5 | `10700490` | 0.9318 | Euerhardus de Duthe prov. de s. Petri Traiectensis etas s. Plechelmi Aldensal. Traiectensis diocesis ecclesia can. sub expect. preb. 20 aprilis 1455 L 499 90v-92v. presbiter Osnaburgensis di… |
| Qwen3-Embedding-0.6B | 1 | `10605372` | 0.6420 | Theodericus de Clivis  cler. Traiectensis diocesis de prov. si neutri de can. etas preb. ecclesia s. Salvatoris Traiectensis (16 marca argenti), sup. quibus vac. per obitum  Gerardi Zelinghe… |
| Qwen3-Embedding-0.6B | 2 | `11002939` | 0.6407 | Gisbertus Bindop cler. Traiectensis : de can. etas preb. ecclesia s. Petri Traiectensis (8 marca argenti) vac. p. resign. cler. Cameracen. diocesis d. 9nov[74] prov. fuit 1. augustus 75 S 72… |
| Qwen3-Embedding-0.6B | 3 | `10700490` | 0.6305 | Euerhardus de Duthe prov. de s. Petri Traiectensis etas s. Plechelmi Aldensal. Traiectensis diocesis ecclesia can. sub expect. preb. 20 aprilis 1455 L 499 90v-92v. presbiter Osnaburgensis di… |
| Qwen3-Embedding-0.6B | 4 | `10900378` | 0.6218 | Baldewinus de Randen presbiter Traiectensis diocesis magister in art. de can. etas preb. ecclesia s. Lebuini Daventrien. Traiectensis diocesis (10 map ) vac. po Goswini de Velmede Hugonis ca… |
| Qwen3-Embedding-0.6B | 5 | `10500584` | 0.6206 | Augustinus (Petri) de Lapide (de Steyn)  presbiter Traiectensis diocesis, magister in art. etas licentiatus in leges de surrog. ad iuris (usw.) Jacobi Petri litterarum apostolicarum abbrevia… |

## Candidate audit

January candidates are the baseline inventory, not all encoded in this bounded pilot. `thenlper/gte-large` is the English GTE model, not a newer multilingual GTE. The Latin fine-tune is not assumed to have a valid derivative licence or proven RG quality. The two sentence-transformers MPNet models are distinct: v1 production is **paraphrase-multilingual-mpnet-base-v2**; v2's V-4 draft names **all-mpnet-base-v2**. Existing vectors cannot be called interchangeable across that difference.

The following model-card audit was checked on 2026-10-20. Parameter/weight estimates, token limits, pooling contracts and licences come from linked primary cards/configurations. Leaderboard numbers are deliberately not used as RG quality evidence. No API-only model is a candidate. CPU figures below are local measurements only for the four pilot models; all other CPU values are unknown, not inferred from GPU leaderboards.
**Memory arithmetic (research estimates):** fp16 storage = 2 bytes per floating parameter / 1e9 GB. The weight-only device footprint is approximately the same; illustrative total VRAM budgets below assume short inputs (128-256 tokens), inference, batch 1, and a compatible backend. They include rough runtime/activation headroom, are not measurements or fit guarantees, and do not apply at maximum context. CPU may use fp32 (about twice fp16 weight memory); conversion/load peaks add memory. EmbeddingGemma specifically does not support fp16 activations; use bf16/fp32. [Gemma card](https://huggingface.co/google/embeddinggemma-300m)

**Flat index arithmetic:** exactly `72,070 × dimension × 4` bytes for one float32 dense vector per entry. MiB = bytes / 1,048,576. This excludes IDs, metadata, text, ANN graph/allocator overhead, sparse or multi-vector data, and duplicate indexes. Reducing output dimensions saves index storage, not the transformer's weight memory. The table uses default/full dimensions.

Prefix codes: `N` = no text prefix documented; `E` = E5 `query: ` / `passage: `; `I` = E5-instruct `Instruct: {task}\nQuery: {query}`, raw documents; `Q` = Qwen `Instruct: {task}\nQuery:{query}`, raw documents (card examples differ on the space after colon; freeze the chosen template); `G` = Gemma `task: search result` query prompt and document title/text prompt; `M` = Nomic `search_query: ` / `search_document: `; `J` = Jina retrieval task adapters, not literal prefixes; `S` = `Query: ` / `Candidate: `; `NA` = not a sentence retrieval model. Follow complete model pipelines; a generic feature-extraction call alone is insufficient. Sources for each code and pooling choice are the corresponding row's card/config.

| Exact public model ID / primary sources | Licence; gate | Parameters (M) | Selected checkpoint bytes | fp16 weights / illustrative total VRAM (GB; estimates) | Max input tokens | Prefix; pooling | Dimensions | Flat float32 index at 72,070 (bytes; MiB) | CPU seconds/query (local median) | Assessment |
|---|---|---:|---:|---|---:|---|---:|---:|---:|---|
| [sentence-transformers/paraphrase-multilingual-mpnet-base-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-mpnet-base-v2) ([API](https://huggingface.co/api/models/sentence-transformers/paraphrase-multilingual-mpnet-base-v2?blobs=true)) | apache-2.0; open | 278.04 | 1,112,201,288 | 0.556 / 1-2 | 128 | N; mean | 768 | 221,399,040; 211.14 | 0.169 measured | January; multilingual, but no RG evidence |
| [sentence-transformers/all-mpnet-base-v2](https://huggingface.co/sentence-transformers/all-mpnet-base-v2) ([API](https://huggingface.co/api/models/sentence-transformers/all-mpnet-base-v2?blobs=true)) | apache-2.0; open | 109.49 | 437,971,872 | 0.219 / 0.5-1.5 | 384 | N; mean | 768 | 221,399,040; 211.14 | unmeasured | January; English control, weak language match |
| [thenlper/gte-large](https://huggingface.co/thenlper/gte-large) ([API](https://huggingface.co/api/models/thenlper/gte-large?blobs=true)) | mit; open | 335.14 | 670,332,568 | 0.670 / 1-2 | 512 | N; mean | 1024 | 295,198,720; 281.52 | unmeasured | January; English control, not multilingual GTE |
| [sentence-transformers/LaBSE](https://huggingface.co/sentence-transformers/LaBSE) ([API](https://huggingface.co/api/models/sentence-transformers/LaBSE?blobs=true)) | apache-2.0; open | 471.52 | 1,886,096,872 (2 files) | 0.943 / 2-4 | 256 | N; CLS + dense + normalize | 768 | 221,399,040; 211.14 | unmeasured | January; translation-alignment baseline |
| [intfloat/multilingual-e5-large](https://huggingface.co/intfloat/multilingual-e5-large) ([API](https://huggingface.co/api/models/intfloat/multilingual-e5-large?blobs=true)) | mit; open | 559.89 | 2,239,611,368 | 1.120 / 2-4 | 512 | E; mean + normalize | 1024 | 295,198,720; 281.52 | unmeasured | January; multilingual retrieval baseline |
| [silencesys/paraphrase-xlm-r-multilingual-v1-fine-tuned-for-latin](https://huggingface.co/silencesys/paraphrase-xlm-r-multilingual-v1-fine-tuned-for-latin) ([API](https://huggingface.co/api/models/silencesys/paraphrase-xlm-r-multilingual-v1-fine-tuned-for-latin?blobs=true)) | **unspecified**; open | ~278.04 | 1,112,244,081 | 0.556 / 1-2 | 512 | N; CLS | 768 | 221,399,040; 211.14 | unmeasured | January; Latin adaptation, unclear licence/evaluation |
| [sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) ([API](https://huggingface.co/api/models/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2?blobs=true)) | apache-2.0; open | 117.65 | 470,641,600 | 0.235 / 0.5-1.5 | 128 | N; mean | 384 | 110,699,520; 105.57 | unmeasured | January; useful small CPU control |
| [BAAI/bge-m3](https://huggingface.co/BAAI/bge-m3) ([API](https://huggingface.co/api/models/BAAI/bge-m3?blobs=true)) | mit; open | ~567.75 | 2,271,145,830 encoder; auxiliary .pt heads excluded | 1.136 / 2-4 | 8192 | N; CLS dense + normalize | 1024 | 295,198,720; 281.52 | 0.385 measured | Pilot 1; dense output only initially |
| [intfloat/multilingual-e5-large-instruct](https://huggingface.co/intfloat/multilingual-e5-large-instruct) ([API](https://huggingface.co/api/models/intfloat/multilingual-e5-large-instruct?blobs=true)) | mit; open | 559.89 | 1,119,825,680 | 1.120 / 2-4 | 512 | I; mean + normalize | 1024 | 295,198,720; 281.52 | 1.583 measured | Pilot 2; query instructions |
| [Qwen/Qwen3-Embedding-0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) ([API](https://huggingface.co/api/models/Qwen/Qwen3-Embedding-0.6B?blobs=true)) | apache-2.0; open | 595.78 | 1,191,586,416 | 1.192 / 2-4 | 32768 | Q; last token + normalize | 1024 | 295,198,720; 281.52 | 2.792 measured | Pilot 3; decoder architecture feasibility risk |
| [Qwen/Qwen3-Embedding-4B](https://huggingface.co/Qwen/Qwen3-Embedding-4B) ([API](https://huggingface.co/api/models/Qwen/Qwen3-Embedding-4B?blobs=true)) | apache-2.0; open | 4021.77 | 8,043,592,088 (2 files) | 8.044 / 10-14 | 32768 | Q; last token + normalize | 2560 | 737,996,800; 703.81 | unmeasured | Defer: CPU cost and memory |
| [Qwen/Qwen3-Embedding-8B](https://huggingface.co/Qwen/Qwen3-Embedding-8B) ([API](https://huggingface.co/api/models/Qwen/Qwen3-Embedding-8B?blobs=true)) | apache-2.0; open | 7567.30 | 15,134,634,568 (4 files) | 15.135 / 18-24 | 32768 | Q; last token + normalize | 4096 | 1,180,794,880; 1126.09 | unmeasured | Defer: CPU cost and memory |
| [google/embeddinggemma-300m](https://huggingface.co/google/embeddinggemma-300m) ([API](https://huggingface.co/api/models/google/embeddinggemma-300m?blobs=true)) | gemma; **gated** (accept terms) | 307.58 | 1,230,360,616 (3 files) | 0.615 / 1-2 bf16; fp16 unsupported | 2048 | G; mean + learned dense modules | 768 | 221,399,040; 211.14 | unmeasured | Reserve: gate/terms and dtype constraints |
| [ibm-granite/granite-embedding-107m-multilingual](https://huggingface.co/ibm-granite/granite-embedding-107m-multilingual) ([API](https://huggingface.co/api/models/ibm-granite/granite-embedding-107m-multilingual?blobs=true)) | apache-2.0; open | 106.99 | 214,000,232 | 0.214 / 0.5-1.5 | 512 | N; CLS + normalize | 384 | 110,699,520; 105.57 | unmeasured | Older small multilingual Granite |
| [ibm-granite/granite-embedding-278m-multilingual](https://huggingface.co/ibm-granite/granite-embedding-278m-multilingual) ([API](https://huggingface.co/api/models/ibm-granite/granite-embedding-278m-multilingual?blobs=true)) | apache-2.0; open | 278.04 | 556,109,872 | 0.556 / 1-2 | 512 | N; CLS + normalize | 768 | 221,399,040; 211.14 | unmeasured | Older multilingual Granite |
| [ibm-granite/granite-embedding-97m-multilingual-r2](https://huggingface.co/ibm-granite/granite-embedding-97m-multilingual-r2) ([API](https://huggingface.co/api/models/ibm-granite/granite-embedding-97m-multilingual-r2?blobs=true)) | apache-2.0; open | 97.44 | 194,889,568 | 0.195 / 0.5-1.5 | 32768 | N; CLS + normalize | 384 | 110,699,520; 105.57 | unmeasured | Best CPU reserve; Latin not enhanced-support language |
| [ibm-granite/granite-embedding-311m-multilingual-r2](https://huggingface.co/ibm-granite/granite-embedding-311m-multilingual-r2) ([API](https://huggingface.co/api/models/ibm-granite/granite-embedding-311m-multilingual-r2?blobs=true)) | apache-2.0; open | 311.66 | 623,341,952 | 0.623 / 1-2 | 32768 | N; CLS + normalize | 768 | 221,399,040; 211.14 | unmeasured | Current larger Granite; reserve |
| [nomic-ai/nomic-embed-text-v2-moe](https://huggingface.co/nomic-ai/nomic-embed-text-v2-moe) ([API](https://huggingface.co/api/models/nomic-ai/nomic-embed-text-v2-moe?blobs=true)) | apache-2.0; open | 475.29 total; ~305 active | 1,901,187,232 | 0.951 / 2-4 | 512 | M; mean + normalize | 768 | 221,399,040; 211.14 | unmeasured | Reserve: custom code/MoE backend friction |
| [jinaai/jina-embeddings-v3](https://huggingface.co/jinaai/jina-embeddings-v3) ([API](https://huggingface.co/api/models/jinaai/jina-embeddings-v3?blobs=true)) | cc-by-nc-4.0; open | 572.31 | 1,144,685,320 | 1.145 / 2-4 | 8192 | J; task adapter + mean + normalize | 1024 | 295,198,720; 281.52 | unmeasured | NC restriction; custom code |
| [bowphs/SPhilBerta](https://huggingface.co/bowphs/SPhilBerta) ([API](https://huggingface.co/api/models/bowphs/SPhilBerta?blobs=true)) | apache-2.0; open | 135.19 | 540,803,024 | 0.270 / 0.5-1.5 | 128 | N; mean | 768 | 221,399,040; 211.14 | unmeasured | Sentence encoder; classical Latin/Greek/English |
| [julian-schelb/SPhilBerta-latin-intertextuality-v1](https://huggingface.co/julian-schelb/SPhilBerta-latin-intertextuality-v1) ([API](https://huggingface.co/api/models/julian-schelb/SPhilBerta-latin-intertextuality-v1?blobs=true)) | **unspecified**; open | 135.19 | 540,798,824 | 0.270 / 0.5-1.5 | 128 | S; mean | 768 | 221,399,040; 211.14 | unmeasured | Sentence encoder; Latin intertextuality specialization |
| [sebastian-reichbauer/DistilSPhilBERTa](https://huggingface.co/sebastian-reichbauer/DistilSPhilBERTa) ([API](https://huggingface.co/api/models/sebastian-reichbauer/DistilSPhilBERTa?blobs=true)) | **unspecified**; open | 135.19 | 540,798,824 | 0.270 / 0.5-1.5 | 128 | N; mean | 768 | 221,399,040; 211.14 | unmeasured | Sentence encoder; alignment tuning, not smaller weights |
| [itserr/Latin-BERT-W_VULG-S_VL](https://huggingface.co/itserr/Latin-BERT-W_VULG-S_VL) ([API](https://huggingface.co/api/models/itserr/Latin-BERT-W_VULG-S_VL?blobs=true)) | **unspecified**; open | 111.31 | 445,259,820 | 0.223 / 0.5-1.5 | 512* | N; mean (custom retriever) | 768 | 221,399,040; 211.14 | unmeasured | Contrastive sentence retriever; Bible-domain |
| [itserr/Latin-BERT-W_VULG-S_VL-Synt](https://huggingface.co/itserr/Latin-BERT-W_VULG-S_VL-Synt) ([API](https://huggingface.co/api/models/itserr/Latin-BERT-W_VULG-S_VL-Synt?blobs=true)) | **unspecified**; open | 111.31 | 445,259,820 | 0.223 / 0.5-1.5 | 512* | N; mean (custom retriever) | 768 | 221,399,040; 211.14 | unmeasured | As above, synthetic hard negatives |
| [itserr/LaBERTa-W_VULG-S_VL](https://huggingface.co/itserr/LaBERTa-W_VULG-S_VL) ([API](https://huggingface.co/api/models/itserr/LaBERTa-W_VULG-S_VL?blobs=true)) | **unspecified**; open | 125.98 | 503,938,092 | 0.252 / 0.5-1.5 | 512* | N; mean (custom retriever) | 768 | 221,399,040; 211.14 | unmeasured | Contrastive sentence retriever; Bible-domain |
| [itserr/LaBERTa-W_VULG-S_VL-Synt](https://huggingface.co/itserr/LaBERTa-W_VULG-S_VL-Synt) ([API](https://huggingface.co/api/models/itserr/LaBERTa-W_VULG-S_VL-Synt?blobs=true)) | **unspecified**; open | 125.98 | 503,938,092 | 0.252 / 0.5-1.5 | 512* | N; mean (custom retriever) | 768 | 221,399,040; 211.14 | unmeasured | As above, synthetic hard negatives |
| [bowphs/LaBerta](https://huggingface.co/bowphs/LaBerta) ([API](https://huggingface.co/api/models/bowphs/LaBerta?blobs=true)) | apache-2.0; open | 126.03 | 504,155,016 | 0.252 / 0.5-1.5 | 512* | NA; token outputs; no trained sentence pooling | 768 | 221,399,040; 211.14 | unmeasured | Masked LM: exclude from drop-in pilot |

`512*` means encoder architectural ceiling, not a verified repository inference default: the ITSERR custom wrapper lacks `sentence_bert_config.json`; inspect its tokenizer/chunking implementation before use. Base LaBERTa's 514 position slots include special-token offsets. Operational ST limits matter: multilingual MPNet and MiniLM are configured at 128, all-MPNet at 384, and LaBSE at 256 despite larger underlying position tables. [MPNet setting](https://huggingface.co/sentence-transformers/paraphrase-multilingual-mpnet-base-v2/blob/main/sentence_bert_config.json), [MiniLM setting](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/blob/main/sentence_bert_config.json), [all-MPNet setting](https://huggingface.co/sentence-transformers/all-mpnet-base-v2/blob/main/sentence_bert_config.json), [LaBSE setting](https://huggingface.co/sentence-transformers/LaBSE/blob/main/sentence_bert_config.json), [ITSERR configuration](https://huggingface.co/itserr/LaBERTa-W_VULG-S_VL/blob/main/config.json)

- **Checkpoint conventions:** LaBSE includes its separate dense module; Gemma includes two separate dense modules (the Hub root tensor count is 302.86M, the full wrapper roughly 307.58M). BGE's parameter count is estimated from XLM-R configuration with extended positions; selected bytes exclude optional sparse/ColBERT heads. Qwen 4B/8B sum their shards; root configuration position limits are larger for 4B/8B, but their published embedding context is 32K, which is the supported limit used here. [LaBSE files](https://huggingface.co/sentence-transformers/LaBSE/tree/main), [Gemma files](https://huggingface.co/google/embeddinggemma-300m/tree/main), [BGE config](https://huggingface.co/BAAI/bge-m3/blob/main/config.json), [Qwen4B card](https://huggingface.co/Qwen/Qwen3-Embedding-4B)
- **Licence exceptions:** Jina v3's downloadable weights are CC-BY-NC-4.0; the card directs commercial users to separate commercial arrangements. This is not a permissive default production candidate. Gemma uses custom Gemma terms and a Hugging Face access acknowledgement; it is not marked NC, but has use/distribution obligations. Its public API currently says `gated: manual` while the page says acknowledgement requests are immediate. No gate was accepted here. Unspecified derivative licences remain unresolved even when their base is Apache-2.0. [Jina licence/card](https://huggingface.co/jinaai/jina-embeddings-v3), [Gemma gate/card](https://huggingface.co/google/embeddinggemma-300m), [Gemma terms](https://ai.google.dev/gemma/terms)
- **Prefix details:** E5 requires English `query: ` and `passage: ` even for non-English inputs; E5-instruct instead needs the task sentence only on queries. Jina uses `retrieval.query` and `retrieval.passage` task selection; use the trained adapter pipeline. Nomic explicitly requires search prefixes. Gemma query text is `task: search result | query: {content}` and documents are `title: none | text: {content}` unless a real title is supplied. Framework prompts may add these automatically: prevent double-prefixing. [E5](https://huggingface.co/intfloat/multilingual-e5-large), [E5-instruct](https://huggingface.co/intfloat/multilingual-e5-large-instruct), [Jina](https://huggingface.co/jinaai/jina-embeddings-v3), [Nomic](https://huggingface.co/nomic-ai/nomic-embed-text-v2-moe), [Gemma prompt instructions](https://huggingface.co/google/embeddinggemma-300m)
- **Output-size choices:** Qwen supports Matryoshka output sizes (0.6B: 32-1,024; 4B/8B up to 2,560/4,096). Gemma supports 768/512/256/128; Nomic advertises 768 to 256; Granite 311M R2 supports 768/512/384/256/128 while 97M R2 is fixed 384. Jina supports reduced dimensions including 32/64/128/256/512/768/1,024. Re-normalize after truncation and preserve full dimensions for the first controlled quality comparison. [Qwen](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B), [Gemma](https://ai.google.dev/gemma/docs/embeddinggemma/model_card), [Nomic](https://huggingface.co/nomic-ai/nomic-embed-text-v2-moe), [Granite R2](https://huggingface.co/ibm-granite/granite-embedding-311m-multilingual-r2), [Jina](https://huggingface.co/jinaai/jina-embeddings-v3)
- **Implementation:** Nomic and Jina card examples require `trust_remote_code=True`; audit and pin the referenced custom implementation before a later run. Nomic is 475M total/~305M active, so total weights still occupy memory. Its configuration contains 2,048 positions but the sentence encoder/card supports 512; use 512. [Nomic](https://huggingface.co/nomic-ai/nomic-embed-text-v2-moe), [Jina](https://huggingface.co/jinaai/jina-embeddings-v3)

### Inferences
- FP16 is a storage arithmetic baseline, not a recommended universal CPU dtype. Backend/kernel support, batch padding and actual token lengths can reverse an expected speed ranking. GPU publisher throughput tables are not CPU measurements.
- For index planning, 384d is 110,699,520 bytes (105.57 MiB), 768d is 221,399,040 (211.14 MiB), 1,024d is 295,198,720 (281.52 MiB). A 4,096d index is 1,180,794,880 bytes (1,126.09 MiB), before metadata/ANN overhead. These are deterministic calculations, not measurements.

### Gaps
- Exact practical memory requirements remain unmeasured. The illustrative VRAM budgets deliberately do not cover max-context inference, larger batches, quantization, or library conversion peaks.
- Original Latin-BERT is available from its author repository rather than a standardized sentence-transformers release. A checkpoint-size audit of that base model is outside this sentence-candidate shortlist. Its ~111M/512-token architecture is documented in a later public repackaging; do not conflate that repackaging with original author distribution. [Original](https://github.com/dbamman/latin-bert), [repackaging](https://huggingface.co/latincy/latin-bert)


SPhilBERTa is a sentence encoder, but original Latin-BERT and base LaBERTa are token/masked-language models, not drop-in sentence retrievers. The ITSERR Bible-domain models are contrastive retrievers with custom loading and undeclared derivative licences; German transfer and RG quality remain unverified. The Latin-named silencesys card reports denoising-autoencoder training and no retrieval evaluator, so its name is not evidence of better RG retrieval. Keep only clearly licensed sentence encoders in a public deployment shortlist. Consult the retained audit for the full Latin-specific discussion.

### Measured CPU query latency and memory

Warm, single-query encoding on this PC, eight torch threads, fp32, 20 fixed queries spread across the 5,000 sample records, with each model's declared pilot cap. GPU memory is released before CPU timing. This is **not the server's latency**, excludes model load and index search, and mixes lengths. The small p95 is noisy; other programs were not stopped. CPU weight memory can be roughly double fp16 weights and load/conversion peaks can be higher.

| Encoder | Median seconds | p95 seconds | Peak GPU allocation (GiB) | GPU-stage elapsed seconds |
|---|---:|---:|---:|---:|
| Production multilingual MPNet | 0.169 | 0.927 | 0.61 | 24.5 |
| BGE-M3 | 0.385 | 2.152 | 1.26 | 26.3 |
| E5-large-instruct | 1.583 | 3.590 | 1.24 | 26.3 |
| Qwen3-Embedding-0.6B | 2.792 | 12.651 | 3.53 | 119.6 |

Peak allocation is the torch process allocation, not total board usage; other programs used about 3 GiB at the start. The process limit was 78% of the 24 GiB card, with conservative batches. GPU-stage elapsed includes some CPU ranking/bootstrap work, so it is not pure kernel time. Exploratory diagnostic reruns were followed by a serial final pass; only that pass supplies reported latency/timing. No full corpus was encoded. Model processes exit between runs; no other application's process was stopped.

## Human review and optional judge

Open [the blinded sheet](../../../.local/embedding-eval/review/human-review.html). It contains 20 queries: 15 sampled original-entry queries across all ten volumes and five German task probes. Each pool is the deduplicated union of each of the four encoders' top five. Model names, ranks and scores are hidden, and candidates are shuffled. IDs remain visible for historical checking. Four independent ratings are blank: useful annotation example, same topic/relation, same entity/institution, equivalent record/assertion. A reason field catches misleading formulae and expansion errors. Do not inspect `blind-key.json` until ratings are frozen. Export the ratings JSON; local browser storage is not a backup.

This is a small convenience/stress sample, not a population study. Query and candidate selection is biased by the tested models, so add judged lexical-only hits and hard negatives before a final comparison. Score MRR/nDCG/precision on the pooled ratings and bootstrap by query. Keep useful-example judgements distinct from identity. The sheet is prepared but **not filled by the agent**.

No LLM judge was run. If added later, use a public local judge from a different family than the embeddings it judges, keep the same blinded rubric, and freeze human labels before examining judge output. Report weighted agreement and disagreement cases against human ratings on the same query-candidate pairs, plus a prevalence-aware statistic such as weighted Cohen's kappa. Judge output is a weak extra signal and cannot replace expert annotation. Agreement is currently not measurable.

## Proposed phase 2: bounded by two GPU hours

Run five primary models: production multilingual MPNet (control), E5-large-instruct (retrieval candidate), BGE-M3 (longer-context and no instruction asymmetry), Granite 97M multilingual R2 (CPU-focused reserve), and SPhilBERTa (clearly licensed Latin sentence-encoder diagnostic). Add Qwen0.6B as a sixth only if its blinded semantic gains justify its measured CPU cost. This is a proposed experiment, not a switch decision. Do not add Qwen4B/8B to a CPU-query deployment without a separate latency justification.

Freeze corpus version and candidate scopes. Complete the expert-pair recall/MRR test for new models with the same historical ontology vocabulary, then ask historians to expand it with RG 10, later subentries, rare labels, hard negatives and held-out entries. Add actual entity-confirmed cross-volume pairs and resolve explicit references; the current string anchors are insufficient. Detect near-duplicates lexically, adjudicate them, and test model recall without allowing near-duplicate leakage across evaluation splits.

Compare raw, unchanged expanded and an expert-approved corrected expansion version. For production, compare the historical unnormalised mean with normalized means. For all models, compare common-cap and native-cap results; evaluate subentry/chunk aggregation and token-weighted alternatives for long records, avoiding blind concatenation. Evaluate a frozen eligible annotated pool for few-shot selection and measure downstream annotation accuracy with fixed prompts, rather than cosine alone. Add BM25/character matching and reciprocal-rank hybrid search. Validate subset search before top-k across small, large and sparse eligible scopes.

A conservative planning budget is 10 GPU minutes for production variants, 20 each for BGE/E5, 10 for Granite, 10 for SPhilBERTa, and up to 20 for optional Qwen: 90 minutes, leaving 30 minutes for chunking and diagnostic reruns. This is a cap and rough estimate, not a benchmark guarantee. The 5,000-record timings suggest basic whole-record passes fit comfortably, but full-context/chunk runs grow with token count, not record count. Stop at two GPU hours and record any incomplete arm. Model downloads, corpus preprocessing, CPU benchmarking and Johannes's review take additional wall time. No phase-2 job is started here.

Before accepting a switch, the human sheet should settle whether modern encoders improve actual annotation analogues or merely topic matches, whether raw/corrected text beats the legacy expansions, whether German search works, and whether same-name/diocese distractors remain dangerous. A full-corpus ranking may differ from the 5,000-document search space. Acceptance also needs server-CPU measurements with fixed thread count, cold/warm latency, memory, and a declared latency target.

## Reproduction and retained artifacts

Evaluation scripts live on local branch `eval/rg-retrieval`, based on Embedding `dev` at `581d76294180452bab7be72ddaf920168abc6746`. They reuse package expansion and FAISS/SentenceTransformer contracts; v1's average-own-score evaluator was inspected but not reused as a quality metric. Legacy files remain unchanged. Unrelated v2 edits were left alone.

Commands, run from the DMW root (use the retained `.local/embedding-eval/.venv/Scripts/python.exe`):

```powershell
python components/Embedding/scripts/rg_eval_data.py --corpus legacy/corpus/RG_data/rg_json --output .local/embedding-eval/data
python components/Embedding/scripts/rg_eval_pilot.py --output .local/embedding-eval --model production --revision <recorded SHA>
# Repeat serially for bge-m3, e5-instruct, qwen-0.6b with their recorded SHAs.
python components/Embedding/scripts/rg_eval_pilot.py --output .local/embedding-eval --model char-tfidf
python components/Embedding/scripts/rg_eval_expert.py --output .local/embedding-eval --repo legacy/deps/Ontology-Development
python components/Embedding/scripts/rg_eval_expert.py --output .local/embedding-eval --model production
# Repeat the expert command serially for the other three models.
python components/Embedding/scripts/rg_eval_analysis.py --output .local/embedding-eval
python components/Embedding/scripts/rg_eval_review.py --output .local/embedding-eval
```

`rg_eval_data --output` names the data directory, whereas other scripts' `--output` names the run root. Never run encoders concurrently. Hub downloads are unauthenticated, pinned, and stored under the run root's `hf` directory. `trust_remote_code=False`. The frozen controls are read through `git show`; no legacy branch checkout occurs.

| Model | Recorded Hub revision |
|---|---|
| sentence-transformers/paraphrase-multilingual-mpnet-base-v2 | `4328cf26390c98c5e3c738b4460a05b95f4911f5` |
| BAAI/bge-m3 | `5617a9f61b028005a4858fdac845db406aefb181` |
| intfloat/multilingual-e5-large-instruct | `274baa43b0e13e37fafa6428dbc7938e62e5c439` |
| Qwen/Qwen3-Embedding-0.6B | `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3` |

Environment: torch `2.11.0+cu128`, sentence-transformers `6.1.0`, transformers `5.20.2`, faiss-cpu `1.15.1`, numpy `2.5.4`; CUDA runtime `12.8`, NVIDIA driver `610.88`, RTX 4090 24 GiB, Windows 11, Python 3.12.10. CPU: AMD Ryzen 7 7800X3D. Pin package versions from `environment-freeze.txt`; numerical ties and fp16 rounding can vary across kernels.

Retained under `.local/embedding-eval/`: exact sample and source statistics; downloaded model snapshots; float32 corpus/query vectors and top-ten neighbours; metrics with complete CPU samples; expert source/ontology snapshots and per-label ranks; raw-versus-expanded and aggregation diagnostics; the review HTML and separate key; model-card/config snapshots with source manifest; logs and package freeze. No container or Docker resource was created. These support the planned phase-2 reuse; they are outside the component/v2 tracked source trees.

Space accounting and verification are recorded in `completion.json` in that directory and appended below after final checks. The pilot report does not claim a calibrated equivalence threshold, validated NER improvement, or deployment-ready replacement.

### Final verification and space

Artifact checks passed: exact sample strata and unique IDs; workbook/YAML equality; finite unit vectors; independent exact-ranking comparisons against FAISS; expert recall/MRR arithmetic; and all 354 blinded candidates unreviewed. Ruff check and formatting pass for the seven evaluation scripts.

Retained logical size is 10.40 GiB: model snapshots 5.37 GiB, the reusable CUDA environment 4.50 GiB, vectors/rankings 179.7 MiB, and other data/research/review files. These are logical file sizes, not unique physical allocation; package caches may use hardlinks.

Recorded encoding/diagnostic-stage elapsed time across successful retained logs, including exploratory reruns, is 7.5 minutes. These timers include some CPU diagnostics and exclude checkpoint loading/downloads and CPU latency measurement; they are not pure GPU kernel time. The run remained within the 45-GPU-minute pilot allowance. Only final serial passes supply the reported results.

Automatic approval review rejected deletion of the verified disposable `uv-cache` path, with reason “blocked by policy.” It remains at 342.9 MiB. No alternate deletion was attempted. **Reclaimed space: 0 bytes.** No owned container remains; none was created. Full-corpus phase 2 was not started.

## Phase 2

2026-10-20. **Retain MPNet provisionally:** raw text, normalized 128-token chunk means, equal-weight lexical RRF (`k=60`, depth 100). No semantic winner is established. E5 is the strongest challenger, but the paired 95% bootstrap interval for E5 minus MPNet is -0.6 to +7.3 Recall@10 percentage points; its CPU median is 3.3x higher. Granite is faster, with weaker labelled ranks.

All six models encoded 72,696 documents raw and expanded, discarding zero tokens. The same 5,000 query IDs search the full corpus, excluding self. Expert controls use 725 labels and ten selected passages; nine normalize identically, RG 5/1 changed. These are not annotation-utility or identity gold labels.

| Model | Expert R@10/MRR | Anchor Hit@5 %, dense → hybrid (name/diocese/church) | Hub % | CPU s median/p95 | Licence |
|---|---:|---|---:|---:|---|
| [MPNet](https://huggingface.co/sentence-transformers/paraphrase-multilingual-mpnet-base-v2/blob/4328cf26390c98c5e3c738b4460a05b95f4911f5/README.md) | 3.1%/0.154 | 26.7/88.1/50.6 → 40.0/94.9/65.2 | 17.4 | 0.105/0.670 | Apache-2.0 |
| [BGE-M3](https://huggingface.co/BAAI/bge-m3/blob/5617a9f61b028005a4858fdac845db406aefb181/README.md) | 2.0%/0.088 | 60.0/89.7/54.5 → 52.5/93.0/67.4 | 16.3 | 0.202/1.638 | MIT |
| [E5-instruct](https://huggingface.co/intfloat/multilingual-e5-large-instruct/blob/274baa43b0e13e37fafa6428dbc7938e62e5c439/README.md) | 6.1%/0.277 | 53.3/90.3/60.6 → 49.2/95.6/71.6 | 57.3 | 0.346/2.537 | MIT |
| [Granite97M-R2](https://huggingface.co/ibm-granite/granite-embedding-97m-multilingual-r2/blob/835ad14087e140460703cf0fae09f97d469d65c2/README.md) | 1.7%/0.047 | 82.5/83.7/40.8 → 64.2/94.5/65.4 | 21.4 | 0.064/0.205 | Apache-2.0 |
| [SPhilBERTa](https://huggingface.co/bowphs/SPhilBerta/blob/5d0736d2df4063b862e186e7224e3066cd16ad2c/README.md) | 0.0%/0.022 | 11.7/70.0/30.4 → 28.3/90.6/62.5 | 14.4 | 0.079/0.488 | Apache-2.0 |
| [Qwen0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B/blob/97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3/README.md) | 2.4%/0.187 | 55.0/90.7/58.1 → 49.2/95.3/68.1 | 48.9 | 0.749/2.723 | Apache-2.0 |
| Lexical | 5.9%/0.401 | 35.0/92.8/71.1 → — | 20.7 | — | n/a |

Hubness: top 1% of documents' share of top-fives. CPU: 20 warm queries, fp32, eight 7800X3D threads; load/search excluded. RRF gains MPNet 6.8/14.6 points for diocese/church; lexical-only church remains better. Expansion lowers MPNet church hits 4.3 points and retains the demonstrated conjunction corruption.

[Source manifest](../../../.local/embedding-eval/phase2/conversion/manifest.json): XML `335bd2dc`, converter 1.1.0, SHA-256 `878b035110102508fc6505b7e21c3245a5e9a238af3d7f861bf50cb71d210d20`.
[Deliverable manifest](../../../.local/embedding-eval/deliverable/rg.manifest.json): `.local/embedding-eval/deliverable/rg.faiss`; Embedding 0.5.0/`7144980` plus local chunk CLI; MPNet revision `4328cf26390c98c5e3c738b4460a05b95f4911f5`, 768d Flat/IP, all per-document SHA-256s, source commit and preprocessing. Expansion is disabled; frozen table digest `c9dbf88f92ee47729982ffeeee8ecfb8ca5bfc4fd4efc4448b0090f404ea6737` is recorded as unused. All package vectors agree with evaluation vectors (minimum cosine 0.999998).

[Review](../../../.local/embedding-eval/review/human-review.html): ten queries, 200 primary candidates, 162 optional extras; four categories blank. It must settle useful annotation analogues versus topic/name matches, and E5's value. Unrated extras are unknown. [Five searches/top-fives](../../../.local/embedding-eval/phase2/example-searches.json), [diagnostics](../../../.local/embedding-eval/phase2/metrics.json), [reproduction](../../../components/Embedding/scripts/RG_PHASE2.md).

GPU-stage budget: **44.7 minutes** (41.8 encoding, 3.0 package-build wall time); conservative timers include CPU preparation, not kernel-only time. Cleanup: **9.01 GiB logical removed**; 6.46 GiB retained including runtime. No container created.

## Correction and retention update ? 2026-10-25

The 20 Oct summary said ?725 expert-labelled entries?. There were **10 entries scored against 725 candidate labels**. It also called the keyword mix ?as before?; **v1 had no keyword mix**. Phase 2's hybrid is an experiment, not the inherited recipe or the accepted v2 default.

The evaluation code is now pushed on [HisQu/Embedding, `eval/rg-retrieval`](https://github.com/HisQu/Embedding/tree/eval/rg-retrieval). The local evaluation folder now holds results only. Recreating environments, downloaded weights and the deliverable index requires rebuilding them: those recreatable parts were deleted on 25 Oct. Earlier retention sizes and local runtime/deliverable links above describe the historical run, not the current folder.
