# DMW document view

Signed off by Johannes on 24 November 2026 ("Signed off, if anythign is corrected later thats on me"). It supersedes
the parts of [abox-view.md](abox-view.md) AB-5 that said how a project's view is bound, read and checked. Stable IDs:
DV-1 to DV-5 in sections 1 and 2. Built in the four packages of section 6; the as-built notes follow at the end.

## 1. DMW’s document page

**Owner and level.** DMW owns the reader, its interactions and the recorded-statement API. RG owns the arrangement and scholarly vocabulary for its documents. A vita is one document. Use the native reader in Documents, Result, Review and Run. These surfaces keep their own selection, permissions and actions. Groundwork, option 1 · [IM-RULES and IM-DOCUMENTS](../intent-map.md) · [Johannes, 24 November](../sources/johannes-intent-2026-10-27-frontend.md)

- **One document, several representations.** V1 put Text, Annotations, Ontology and linked competency questions in successive blocks on one page. Carry forward that co-presence. Keep text open. Put the selected representation immediately below the text at every width, as Daniel’s page does (Johannes, 25 Nov 02:23: “We are fine with that and based on the width we can put side by side, but usually it wastes a lot of space, daniels layout makes most sense”; this replaces his earlier choice of the representation beside the text in a wide pane). Use the page’s own layout and the existing workspace for opening other views beside it. v1 `MainContent.tsx` (`legacy/dmw/datamodel-workflow/frontend/src/components/MainContent.tsx`) · [F26](../decisions-frontend.md) · [F64](../decisions-frontend.md)
- **Opening choice.** On first open, show statements if any, otherwise annotations if any, otherwise the text on its own. Buttons one click away open the other available representations, including explicitly linked competency questions and other permitted data attached to this document. Remember the person’s choice per project. If that choice is absent on a document, use the opening rule and retain the preference. A change to the data, pane width or language preserves the selected representation while it is available.
- **Connected data.** Follow admitted links to the exact document version, segment or selected result. For a competency question, follow its explicit `test_data` example to that example’s source when present. Show the question as a link to its existing item and retain any selected passage. Corpus-wide questions stay in the Data model. Use attachment counts and status in the Documents sidebar. Reuse its search, selector, Previous, Random and Next. [Question and example references](../../server/src/dmw/content/project/item_contents.py) · [F35](../decisions-frontend.md) · [F88](../decisions-frontend.md)
- **Recorded data.** Read the authorized source version, ordered segments, recorded statement members, original anchor outcomes, result and statement keys, and each result’s ontology version through the one regest-view route. Documents opens accepted heads. An explicit result opens that selection, including a proposal when permitted. A Run’s draft output opens by its entry (`<thread>#<entry>`), admitted by the Run’s project, and reads as recording it would. Preserve result identity and never blend results when rendering a single statement. [Recorded reads](../../server/src/dmw/api/routes/data/regest.py)
  - **As built (M4 P1, `dmw-regest-view/2`).** Module D’s one projection ([regest_view.py](../../server/src/dmw/data/knowledge/graphs/regest_view.py)) serves the parts, each result’s numbered statements (subjects, rows of individual, term or literal values, placed evidence, every anchor outcome, N-Triples for download), each view’s individuals (key, classes, name by D’s one name rule, the first typing statement’s words, mentions) and the terms used with every term above them, from the whole closure’s term cards of each data-model version. Each result names its revision (a result key with its revision, or the entry holding a draft); the document is its id and version. A blank node is an individual scoped to its result. A text in several languages keeps the reader’s. The body is a function of what it names and carries a strong ETag; curation state stays with the result record. A view binding that cannot be read gives the neutral view (DV-5), so the text and statements still show. The examples route returns the same body; an example of plain assertions reads as one statement. Render rules (cards, absorbing, nesting, marks by level) stay in the shared view. · [Review](../../frontend/src/features/knowledgeData/results/AcceptVitaStep.tsx) · [Run output](../../frontend/src/features/threads/entries/InstanceDataOutput.tsx)

### Text, layers and links

- Put slim labelled lines under the exact words. Use the existing measured lanes from Patrick’s annotation view. Wrap at actual line breaks and stack overlaps. Keep the resting text clear. Use the statement’s number across the whole document, then the card’s readable kind (“#2 Vakanz”), as Daniel’s page numbers them (corrected on 25 Nov against his page; it read “a local number where needed”). Give cramped marks a full accessible name. v1 editor (`legacy/dmw/datamodel-workflow/frontend/src/components/ner/AnnotationTextEditor.tsx`) · [Native marks](../../frontend/src/features/sources/document/parts/DocumentParts.tsx)
- The Statements representation activates statement marks. The Annotations representation activates the selected editable annotation set and its marks. The source stays in place when the person switches representation or set. A project may offer a separate graph-mention toggle. In RG this is **Entitätsannotation**. It starts off and adds entity marks alongside statement marks. The toggle changes the marks alone. The grouped entity cards stay reachable either way. An entity mark opens a reading card. An editable mark opens the matching annotation. Daniel’s layer filter
- Hover or focus a mark or a card’s source control to reveal the same pairing in both directions. Click or use the keyboard to open the card and reveal it below any sticky header. The card’s source control reveals and focuses the words, even with the optional entity layer off. On a narrow pane the same action scrolls within the page and offers the return to the words. Keep a shareable target made from the existing document version, segment and result or statement reference. Reopen its representation and target after reload. Preserve focus when regrouping a layer.
- Show the source wording at the mark. In Details, a reader may reveal it on a card when the source is out of view. If a mark cannot be placed, keep the card and show the recorded quote there when available. For a crossing or discontinuous reading, keep one card and link each independently verified span. A composite bracket comes from the recorded reading and its explicit members. Ordinary inferences link to their premises without a bracket.

### Detail levels and entities

DMW supplies one **Essentials / Details / Technical** switch and a per-card **More** fold. Start in Essentials. More opens just that card to Details. A global change updates all cards. The project’s view item chooses the fields in each level. Detail level and mark layer remain independent. Daniel’s defaults and per-card fold are the precedent. Daniel’s levels · [Native level control](../../frontend/src/features/knowledgeData/abox/detailLevel.ts)

| Level | DMW contract | RG first instance |
|---|---|---|
| Essentials | Kind, the shortest useful set of recorded facts and the source link. | Vita overview, participants and roles, specific dates and amounts when present, clause and premise links. Entities show linked mentions and related statements. |
| Details | Additional properties, recorded notes and provenance. Show readings kept after rejection or replacement at their original place. The overview gives their count and a route to reveal them. | Further statement rows, source-date context, identification targets under More, scholarly review links and recorded statuses. |
| Technical | Raw ontology terms, typed values, dates, offsets and evidence structure on demand. | Evidence set → attestations by source → mentions, with identifications and statements using the set. A statement’s evidence-set rows use the ontology’s own relation label. |

RG groups entities into persons, places, benefices, institutions and groups, using its mapped types. Each card shows attested wording with links to the exact mentions and links to the live statements about it. A mark opens that entity’s one card. An entity card’s More reveals what it is identified with. Follow explicit, live evidence and replacement links. Only a single, unambiguous, labelled target of validated identification can supply the display name. Candidate or conflicting identities keep the attested name. Keep candidate status in Technical and omit candidate badges from the reading view. Give orphan attestations a reachable technical entry. A4, N4, E1–E4 · Entity naming · Entity cards and evidence chain

### Terms, work and exceptions

- **Terms and appearance.** Use DMW’s theme tokens, language control, accessible folds and one `TermLink`. Hover or focus shows the term’s label, definition, compact IRI and module. Use “No definition” in the definition slot when empty. Activate the term to open the exact version beside the reading in the existing Data model pane. Keep the reading and its selection in place. Technical may show ontology identifiers and raw values. Keep DMW’s internal IDs out of reading labels. [Term links](../../frontend/src/features/knowledgeData/abox/TermLink.tsx) · [Language and theme](../../frontend/src/ui/controls/LanguageThemeControls.tsx) · [F75](../decisions-frontend.md)
- **Run inputs.** Selecting words offers permitted actions through DMW’s selection control. Edit opens a Run editing flow on those words and the selected annotation set or other editable data, with the source beside it when space allows. Reuse the existing editor and Save/Discard. Save stages the Run’s Change Set through existing review. Ask in chat, rerun, suggest a correction and other processes use the document version, selected span or segment, and selected data references as Run inputs. Open the Run in the workspace. The Run shows the chosen inputs, steps, output and fork basis through its existing parts. Opening and switching representations are reads. [Selection control](../../frontend/src/features/chatReferences/SelectionToChat.tsx) · [Annotation editing](../../frontend/src/features/sources/document/added/AnnotationSetEdit.tsx) · [IM-RULES](../intent-map.md)
- **Diagnostics.** Verify code-point offsets on the pinned source before placing a mark. Compare the slice with `oa:exact` when recorded. Without a quote, require a single authoritative source and in-range offsets. Convert valid offsets to DOM coordinates after checking. One compact warning counts affected marks or view problems. Its details lead to each affected card, source or view field. Give the stored quote, offsets, source and reason for a failed mark in Technical. Ambiguous or disagreeing source evidence leaves the mark unplaced. Keep all verifiable spans, source text and cards readable. A missing translation uses the language fallback. A view read error offers retry when appropriate and leaves the reader usable. [Anchor checks](../../server/src/dmw/data/knowledge/graphs/regest_anchors.py)
- **DV-5 · Generic view.** With no view binding, use source text, admitted attachments, verified marks, and statement cards grouped by segment. Use the recorded class and one row per property. Known terms use the pinned ontology. Unmapped classes and properties still appear. An undeclared term uses a neutral missing-term label linked to Technical, where the original IRI remains visible. Apply the same fallback per unmapped class or unusable rule. A project choosing the generic view is a normal state. An invalid or unreadable binding shows the compact warning.

## 2. The project’s view item

**DV-1 · Yes, as a project plug-in made of data.** It is an ordinary role-bound artifact that DMW reads automatically. The extension point needs a Settings picker, a binding to the exact ontology version, reference checks in Change Sets, and enough shared rendering options for RG. A code plug-in system would also require an executable extension contract and lifecycle. This feature requires the artifact alone. [Current profile](abox-view.md) · [Current Settings](../../frontend/src/projects/settings/SettingsTabs.tsx)

- **What it can say.** Declare page and source classes, membership and corpus order, source roles and text paths, anchor and statement roles, field order and level, related groups, and semantic paths for participants, entities, statuses, supersession, dates and amounts. Pick from DMW’s fixed widgets for source spans, clauses, linked rows, groups, and formatted recorded values. Read domain IRIs and namespace mappings from the artifact or ontology. A mapping can route or lay out recorded relations. It cannot infer a claim or override a term’s label or definition. Keep the scope to the selectors needed by RG’s examples and the generic fallback. Daniel §9.2 and §9.4 · [RG profile today](../../server/seed/rg/items/artifacts/abox-view.json)
- **Format.** Extend the IRI-based JSON content of the existing `dmw-abox-view/1` artifact with compatible optional fields. Keep its current reader working for old items. The artifact has no scripts, HTML, CSS, queries or executable expressions. Daniel prefers RDF for reference checking. The current artifact can declare the same IRI references and pass the same check. Keep SHACL extraction shapes as constraints. Their path, grouping and order conventions can guide the data fields. [Artifact registry](../../server/src/dmw/content/process/artifacts.py) · [Existing item kinds](../../server/src/dmw/content/project/item_kinds.py)
- **DV-2 · Turn it on.** In Project Settings → General, offer **Document view** to authorized project editors. Choose **Generic** or an eligible project artifact. Save through the ordinary Run and Change Set. The choice writes or clears the existing `abox_view` role in `dmw-bindings/1`. The setting reads that role directly. A merged binding makes the view automatic for that version, with no render Run. A review preview uses the candidate binding and modules together. [Project Settings shell](../../frontend/src/projects/settings/ProjectSettingsLayout.tsx) · [Bindings contract](../../server/src/dmw/content/process/bindings.py)
- **DV-4 · Version it with the ontology.** Read the role, item and ontology from the exact project content version recorded with each result. The example path already resolves the role this way. Carry that rule to recorded and proposed results. A page mixing releases displays the version for each result and keeps its item and term links with it. Show a readable release name and list modules and `owl:versionIRI` or `owl:versionInfo` in Technical. Use the file and exact revision as technical provenance when those are absent. An older result with no binding gets the generic view for that release. [Versioned example resolution](../../server/src/dmw/api/routes/data/regest.py) · [Current head-only reader](../../frontend/src/features/knowledgeData/abox/aboxViewProfile.ts)
- **DV-3 · Validate together.** An ontology update reviews its binding and view item in the same Change Set. Check the item schema, role target, declared path and widget types and every referenced term against the candidate ontology with its admitted dependencies. Block activation with a broken mapping. Show the affected field and term so it can be fixed in the same change. A human or an LLM drafts the same item. A reviewer can inspect and edit it and open a native preview after the structural and term checks pass. At read time report missing declared terms, data terms absent from the loaded ontology, and label or definition gaps in the selected language. A locale gap is a warning. [Change Sets](content.md#d-13--checks-on-change-sets) · [Shape term check precedent](../../server/src/dmw/content/services/change_sets/shape_term_references.py)
- **Translate.** DMW translates controls and factual UI states in its existing locale catalogue. The artifact can carry language-tagged presentation headings such as a group title. Ontology terms and recorded labels, remarks and definitions use the language tags on the exact source version. If a translation is absent, show the recorded original and mark its language. The source wording stays as recorded. Fix scholarly wording or missing term translations in the ontology Change Set. Daniel’s language behaviour

## 3. RG’s instance and catalogue ownership

Each of Daniel’s 53 IDs has one primary owner below. Sections 1 and 2 define the shared capability. The RG item binds it to that release’s FCO, FCX and RGO terms. Catalogue

| Owner | IDs |
|---|---|
| DMW mechanism | P1, P2, P4, P5, P6, P7, I2, I3, I4, I5, I6, N1, N3, N4, A1, A2, A3, S1, O1, O2, O3, O4, G1, G2, G3, G4, G5, G6, G7, G8, V1, V3, V4, V5, W1, W2 |
| RG’s view item | N2, N5, A4, A5, S2, S3, S4, S5, S6, S7, E1, E2, E3, V2 |
| RG’s ontology wording | P3, E4 |
| Dropped | I1. The standalone Python-to-HTML page leaves active DMW at cutover. Recorded Run pages remain reachable. |

- **Vita and navigation.** Use the recorded vita label, ordered head and regesta, real counts, source date range when known, and links to the head, regesta, conclusions and entities that exist. Use the RG volume number and print order in the sidebar. The full vita label and position are visible there. Keep the selected vita in the DMW document URL. Use the sidebar’s existing navigation and focus-scoped keyboard action. Daniel’s sort and overview · Overview assembly
- **Statements.** Read from the graph. Use the actual property labels and show editorial labels or comments as such on demand. A clause’s owning statement is given by its explicit `hasLegalClause` relation to the `oa:hasBody` reading. Show the clause once with links from the statements that derive from the reading via `prov:wasDerivedFrom`. A bracket denotes that reading and its verified extent. Follow the explicit relation if it names multiple owners and link each to the one rendering. Keep structure and entity proxies out of the statement count. Daniel’s clause owner rule · Card rows
- **Participants, dates and amounts.** Set the benefice row on a new line under the person and use the ontology’s wording. Link participants whose name comes from another part to that source, such as the vita head. Keep amounts and currencies as stated. Show legacy flat dates where recorded. Read structured `dateRecord` values through their own roles and calendar, with the link to the actual property. The source terminal date and RG IX 00185’s expedition date are source metadata. Show a claim date only when the assertion records one. Where only the source is dated, say so in Details without assigning that date to the event. Keep equally recorded alternative dates and Julian dating visible. Daniel’s date behaviour · [RG date-role definitions](../../server/seed/rg/rg-derived/items/ontology-modules/upstream-rgo-bibliography.ttl)

**Deliberate departures from the catalogue or the standalone implementation**

- I1–I4, O4 and W2 use DMW’s authorized inputs, versioned content and term pane. DMW assembles the selected stored parts. Combine a multi-file TTL fixture in the existing example input. Preserve each file’s blank-node scope and the recorded source and graph links, and pin the exact input files and version for the comparison. The standalone CLI, module-directory flags and fresh HTML generation leave DMW.
- P4, N1, N4, N5 and V2 keep Daniel’s overview, disclosure and navigation tasks in the DMW shell. The chosen representation follows the text at every width (Johannes, 25 Nov 02:23). The existing sidebar owns vita selection and arrows. The three levels belong to the DMW reader. RG declares their contents. The screenshot comparison checks meaning and actions across the layout change.
- S1 keeps ontology-labelled rows and source access. A card stands below the text and leads with its source words, as Daniel’s does. P7 keeps marked readings with a count and reveals them at their place from Details. I6 and G5 group exceptions in one warning with drill-down.
- A2 uses slim lines without a resting fill on the text. A5 gives the composite a distinct bracket, where the inspected pin draws it as another line. A4 keeps RG graph mentions separate from DMW’s editable annotation sets. S5 fixes the stale date link and the missing expedition date. Current `role_words` wording goes back to RG’s ontology. Choose the vita title from the graph or the DMW document’s label, so no inferred petitioner name is needed.
- G7 and V1 add the no-item Finanzberichte fixture for the first release and keep the existing data-only artifact format. DMW adds selection-led editing and other Run actions beyond the catalogue’s read-only scope. Retain the catalogue’s removals of the occurrence network, viewer glosses, redundant wording and reading-view candidate badges.

## 4. What makes today’s view clunky

Source baseline `a3f228565`. The two light-theme walk pictures below are prior RG III 01482 captures. They show an earlier native view and Daniel’s pinned HTML. Counts reflect different outputs in that capture. The pictures establish what was visible, and the current source shows which controls and paths still exist. On this reading task the captured native view rates **4/10** and Daniel’s **7/10** for finding a claim and its words. Fresh after pictures and the retro-theme walk are acceptance work. the UI review skill · [DMW UI standard](../../frontend/docs/ui-primitives.md)

| Exact element and principle | What the reader can do in the target |
|---|---|
| The native picture opens with a technical document key, “32 statements”, and head and person records among numbered claims. The rows repeat “Nicht benannt”. Meaning and focus suffer. `TextWithStatements` already assembles the header and placement. | Recognize the vita and its source order first. Count claims as claims. Open source structure and entity cards at their own links. A single unresolved recorded value stays inspectable in context. |
| Native bars in the older capture show numbers such as `#4`, with full-width spans on structural rows. Daniel’s picture pairs `#1 Provision` with its span and marks `Person` as a separate kind. Meaning is sometimes better in newer native bar pictures, which also show cramped labels. | Find a claim by kind and shared number. Keep structural records out of claim lanes. Turn entity mentions on only when needed. Reach a full label and both ends of a link by keyboard. |
| Native `Details` is the initial level in source. The claim column in the older picture mixes long comments, types, repeated role labels and links that look like primary facts. Daniel’s compact overview and Details folds preserve attention. | Read participants, amounts and dates at a glance. Open an editorial note, a replacement or an evidence chain on demand. Use the same `StatementSummary` in each surface. |
| `DocumentPresentation` can show “Project page”, render time and “Generate again”; `DocumentWithAdditions` still loads presentation state. The reading control exposes an internal process. | Open the document and read the configured view immediately. Starting real work opens a Run with the exact selection shown as input. |
| `DocumentWithAdditions` places anchor outcomes under Technical. Failed placement can look like missing data. | See a compact warning, open the failed anchors and get back to the original card and words. |

[Current native reader](../../frontend/src/features/sources/document/regest/TextWithStatements.tsx) · [Statement rows](../../frontend/src/features/knowledgeData/abox/StatementSummary.tsx) · Presentation switch (`features/presentation/DocumentPresentation.tsx`, removed in package 4) · [Documents diagnostics](../../frontend/src/features/sources/document/added/DocumentWithAdditions.tsx)

## 5. Acceptance and fixtures

For each ID below, put a DMW picture beside the matching Daniel page on the same fixture, language, level and equivalent selection. A single pair may cover several IDs. For interactions use before and after frames. For DMW-only behaviour pair the actual DMW state with Daniel’s nearest reading state and label the difference. Take matching before and after pictures in Light and Retro for the principal path. Mark unexecuted checks. Use the old pair as a visual reference for the new side-by-side captures.

The earlier pair of RG III 01482 pictures (native view and Daniel’s page) lies in local scratch, outside the repository.

| ID | What the reviewer can see |
|---|---|
| P1 | Change a fixture triple and see its row change. Its editorial note stays under More. |
| P2 | Read the pinned term label and definition with no invented claim in the row. |
| P3 | Change an unclear label through the ontology review. A new result uses it, and the original result keeps its old wording. |
| P4 | Open a vita to the overview and Essentials. More reveals just one chosen card’s details. |
| P5 | A historian can point out the person, role and evidence for a provision from the card and its source link. |
| P6 | Open a second vita with a different number of regesta. Its own order, counts and cards appear. |
| P7 | Follow the count to rejected and superseded readings in place under Details. Follow a recorded replacement link. |
| I1 | Documents opens natively with no render control. A previously recorded Run page still opens from its Run. |
| I2 | A split example shows all admitted source parts once and links them to the original statements. A single-part example uses the same reader. |
| I3 | The term card shows the definition from the selected result’s exact module version. |
| I4 | Follow the reviewed item and source versions. Open a stored legacy HTML output only from its Run. |
| I5 | Open the proof for recorded, explicit-result, proposal and example inputs. Its paired pictures and behaviour tests show the same reader on each. |
| I6 | A bad `oa:exact` or ambiguous offset raises one warning. Its card, original quote and reason stay reachable. A valid neighbouring mark remains in place. |
| N1 | Select the vita by full title in Documents. Previous and Next and the selector’s keys update position and URL. Reload opens the selected vita. |
| N2 | Volume IX precedes X and the regesta follow their print order. |
| N3 | At 360 px open the selector, read the full option labels and navigate without horizontal scrolling. |
| N4 | Compare all three levels. Use More on one card. Only Technical exposes raw terms, dates, offsets and the entity chain. |
| N5 | Before any cards, see the title, meaningful counts, recorded date range and jumps to available sections. |
| A1 | Overlapping and wrapped spans occupy lanes directly under their exact words. |
| A2 | Resting text is readable. Marks are thin labelled lines and colour alone never identifies them. |
| A3 | Keyboard focus and hover pair both sides. Activation reveals the card clear of sticky UI. The card returns focus to the words. |
| A4 | Turn entity mentions on and off while statement marks persist. Entity groups remain reachable. Opening editable annotations switches to the selected set. |
| A5 | A non-obstance reading has a bracket linked to its explicit reading and members. A plain inference has premise links. |
| S1 | A card next to a placed mark shows the ontology’s property labels and omits the quote. An unplaceable mark’s card shows the recorded words. |
| S2 | Find one clause row and follow its links from each member to its owner. |
| S3 | Read the person on one line and the ontology-labelled benefice on its own following line. |
| S4 | See “8 Mark Silber” and “Floriner Gulden” where the source records them, with no conversion. |
| S5 | Compare a source date, a claim date, a Julian date and IX 00185’s expedition date. The term pop-up matches the property used. |
| S6 | Follow the note for a participant absent from the passage to the other text that names them. |
| S7 | Find evidence sets at Technical under the ontology’s `usesEntityEvidenceSet` label. |
| E1 | Open one entity card from a mention. Follow another mention and a statement, then open More for identification. |
| E2 | At Technical, unfold a set into attestations and then mentions. Follow a statement that uses the set. |
| E3 | A candidate or conflicting validated target leaves the attested name. A single labelled, validated target can name the card. Raw statuses remain inspectable. |
| E4 | A German-speaking reader can follow the entity and statement rows using the ontology’s terms. No generated gloss is present. |
| O1 | Focus a class, property and vocabulary value. Each pop-up gives the versioned label, definition, compact IRI and module. |
| O2 | Focus a term lacking a definition and read “Keine Definition” in the definition slot. |
| O3 | Switch DE/EN once. Controls, headings, terms and remarks re-render together. A missing translation shows the original and its language. |
| O4 | Activate a term and see the existing Data model pane open at that term’s version beside the unchanged reading position. |
| G1 | A novel class and property are visible in generic rows. An undeclared term also appears in diagnostics. |
| G2 | Open both ontology versions as separate readings. Each shows the matching item’s grouping and paths. |
| G3 | A fixture with a different namespace renders from its declared IRIs with the same native reader. |
| G4 | Open version details and see the module versions or file and revision. |
| G5 | Open the warning and locate an unknown data term, stale mapped term and missing DE label or definition. |
| G6 | Compare two definitions changed between versions. Each reading and pop-up uses its own ontology wording. |
| G7 | Read the evidence index for both RG releases and the no-item Finanzberichte fixture. See the unknown-term and broken-anchor pictures. |
| G8 | Open Finanzberichte and find its own text, marks and rows without RG sections. |
| V1 | Open the reviewed artifact and read its IRI declarations as data. Select it in Settings and reopen Documents. |
| V2 | Walk the RG overview, source spans, clause, statements and entities against Daniel’s page. Follow the same recorded relationships. |
| V3 | Change grouping and order in the item. The same graph values and term wording remain visible. |
| V4 | Review an LLM draft with a dead term. See the failed check, correct the item and open the preview after validation. |
| V5 | Open one mapped and one unmapped class in the same release. The unmapped class has usable generic rows. |
| W1 | Review and merge an ontology term rename with its repaired view item in the same Change Set. Reopen a pre-update Run and see its pinned view. |
| W2 | Follow a term from Documents, Review and Run into the same existing ontology pane. |

**Fixtures.** Use RG III 01482 for the main walk, clause and linked head. Include IV 06680, VI 02029 and IX 00109 from the RG examples. Add IX 00185 for the expedition date. Pin one RG pair to the shipped `946e76d4` ontology source and compatible recorded results, and the other to Daniel’s `c73ab70` baseline with matching instance data. Check the exact module and example revisions before capture. Include a multipart TTL example admitted as one versioned fixture, an unbound class, a stale mapping, a language gap, competing identifications, and ambiguous, reversed, overlapping, wrapped and non-BMP spans. [Seeded examples](../../server/seed/rg/README.md) · [Ontology source history](../../server/seed/rg/rg-derived/history/05-6d053baf9bca.json)

Use a permitted Finanzberichte fixture with a chapter or section, linked and unlinked competency questions, and document versions with text alone, annotations, and statements. Verify the opening choice, remembered choice, 360 px stack, layer switches and readable fallbacks. Walk keyboard-only navigation and loading, empty, error and refused states. Select words and edit, save or discard, and ask in chat. In the Run, inspect inputs, output and fork basis. The same recorded result must have the same claims and anchors when opened from Documents, Result, Review and Run. Compare explicit proposals and mixed releases without substituting the accepted head.

## 6. Packages in deploy order

1. **Versioned view binding.** DMW content owns schema and Change Set checks. Add the Settings binding, release resolution, candidate validation and generic fallback. Demonstrate old and absent bindings and a failed rename. Each released reader can still open existing project data.
2. **Document representations and marks.** DMW Documents and the shared text part own the layout, layer selector, stable links and mark geometry. Ship the native reading and selection flow with the existing statement cards. Prove default, memory, keyboard, narrow layout and Run inputs.
3. **RG reading parity.** Extend the native card, term and evidence owners. Ship RG’s two version-bound artifacts and any needed ontology wording together with their modules. Add the direct example adapter at the admitted example boundary. Walk the paired pictures, including Daniel’s entity details and the Finanzberichte generic case. Use the release owner’s D-7 data step for the exact deployed bindings and modules.
4. **Shared surfaces and cutover.** Move remaining Result, Review and Run reading paths to the shared view and prove the historic links before removal. Delete RG’s active `Render the regests` Workflow, step and `render-regests.py` adapter and its hosted viewer pin from seed and active RG content. Remove the Documents auto-render, page switch and any frame bridge code whose final consumer disappears. Retain the recorded Run outputs, version history and the existing generic Run HTML reader. Check dependencies on archived pins before retiring active items. Live presentation owner (`features/presentation/`, removed in this package) · [RG seed](../../server/seed/rg/seed.json) · [D-7 data precedent](../../server/seed/rg/view-profile/README.md)

## 7. Open questions

**One, for Daniel. Which seeded RG competency questions should link to a particular vita?** V1 displayed questions already attached to a regest. Johannes asks for connected questions. Daniel’s catalogue leaves those links to RG. Of the six seeded questions, two pin the same fictional example with no document source. Four have no pinned example. The options are to curate links for questions with a real example source or keep them corpus-wide. Recommend linking only when Daniel can point to the source the question tests. The generic fixture can prove navigation in either case. v1 question slot (`legacy/dmw/datamodel-workflow/frontend/src/components/MainContent.tsx`) · [Question with a test fixture](../../server/seed/rg/rg-derived/items/competency-questions/which-notice-claims-carry-a-dating-fragment-and-which-events.json) · [Fictional fixture’s source field](../../server/seed/rg/items/few-shot-examples/fictional-petitions-test-data.json)

## As built: package 1, the versioned view binding (2026-11-24)

- **DV-2.** Project Settings › General shows **Document view** (de: **Dokumentansicht**) once the project has a view
  artifact or a binding: **Generic** (de: **Allgemein**) or one of the project's `dmw-abox-view/1` artifacts by name. A
  binding whose view is gone shows as "A view that is no longer available" and can be cleared to Generic. Who may not
  propose changes sees the shared permission notice there instead, and nothing where there is nothing to set. A changed
  choice shows the shared "add to a change set" part; the commit writes or clears `roles.abox_view` in the
  `dmw-bindings/1` artifact found by its schema at the change set's head, and keeps every other binding
  (`features/knowledgeData/abox/documentView/`). Where that tree has none, the project gets its first. No other store.
- **DV-3.** A merge admission (`content/services/change_sets/document_view_admission.py`) judges the tree the merge would
  make: the item bound to `abox_view` must be a `dmw-abox-view/1` artifact, and every term the view names
  (`AboxView.named_terms`) must be a class or a property of the merged version's whole closure, its pinned libraries'
  modules included (`ClosureView.WHOLE`, the closure the web app's term cards read), by the terms gate's rule
  (`shape_term_references.unresolved_terms`, the one checker the shapes use); a term the model names as the
  super-property or super-class of its own terms counts as declared, as RDFS reads `rdfs:subPropertyOf` and
  `rdfs:subClassOf`. A problem names its field and term (`definition_invalid`, `details.problems[].path` such as
  `abox_view.conclusions.premises`). As with shapes violations, only a problem the change brings blocks; one the target
  already has, the same bound item (or the same unusable target), field and term, does not. The check reads nothing
  for a change set that touches no artifact and no ontology module. The review shows what the merge would refuse with
  the other merge blocks, before anyone presses Merge (`merge_blocks.document_view`: field, term and role, from
  `DocumentViewAdmission.brought_now`), with the term's new name where the conflict check found it renamed (16 Dec:
  an import removed a class the bound view named, and the refusal came only at the click). Where giving each
  renamed term its new name and leaving each removed term out of its list clears every such problem and leaves a valid
  view, the review offers that update of the view in the same change set, one button
  (`merge_blocks.document_view_update`, `document_view_updates.view_update`; #283, built provisionally 18 Dec,
  awaiting acceptance); otherwise it says to revise the view. An import's dry run shows the same problems before the
  import starts (checks.md, "Dry run").
- **DV-4.** The reader asks for the view at each result's own content version (`GET …/content/roles/abox_view?version=`),
  once per version (`aboxViewProfile.ts`). Each statement is laid out, numbered and drawn as a card by its release's
  view, with the individuals and types of its own release's results only. Showing each result's release on a mixed
  page is left to package 2.
- **Recorded departure from DV-4** (the orchestrator, 24 Nov, to keep this deploy without visible change): a result
  whose release binds no view reads with the project's current binding, as every result read before views had
  releases; only a release with its own binding uses that. A page's shared parts (header, text heads, entity sections)
  use the view all its releases read with, and the project's current one where they differ. Reason: no stored result
  looks different after this package (RG's results recorded before RG had a binding keep their formatting); the generic
  view stays for a project with no binding at all. DV-4's "an older result without a binding gets the generic view"
  holds for such a project only.
- **One effective view, one group** (the orchestrator, 24 Nov): a page groups its results by the view they read with,
  not by release. Results with the same effective view (the same bound view version, or all falling back to the
  project's current one) form one group and pool names, types, name-only statements and card links as before views
  had releases. A result whose effective view differs is its own group and shares none of these with the others. A
  page whose results all read with one view, as every RG page today, comes out as before this package.
  A release whose view cannot be read reads with the project's current one and joins its group; the warning shows
  only where no view can be read at all.
- **DV-5.** No binding is the generic reading, without a notice. A bound item that is no document view, or a view that
  cannot be read, reads generically with one compact warning above the text.
- RG: its view names `prov:wasDerivedFrom` (`conclusions.premises`), which its modules declare only as the
  super-property of `fco:hasSource`; by the rule above it resolves, so RG's items change nothing.
- Open: the check is not yet shown on the review page before Merge, and a review preview with the candidate view is not
  built; a stored view whose terms the data model has lost reads without a warning.

## As built: package 2, the document page (in progress, 2026-11-24)

- **One representation after the text.** Statements, else annotations, else the text alone; the connected
  competency questions open only when chosen. One shared `SegmentedControl` switches them, first in the reading's one
  control row, followed by that representation's own actions and counts; the level and entity marks stand there with
  Statements only. The choice is kept in the browser per signed-in person and project
  (`representations/useRepresentationChoice.ts`); a choice a document lacks falls back to the rule and stays kept.
  The address keeps `?shown=`, `?statement=<result>#<n>`, `?set=` and `?span=`; choosing a record writes its
  representation too, so a shared address opens it whatever the reader chose before.
- **The representation follows the text** at every width (Johannes, 25 Nov 02:23, replacing the column beside the
  text the orchestrator chose on 24 Nov). After each part, Annotations lists the shown set's spans, grouped by label (the label's chip, then the marked words). A span's words there and its mark lead to each
  other, keyboard focus included; the set chooser and Edit stay in the control row.
- **Marks, as Daniel's viewer draws them** (Johannes, 24 Nov, on boxed labels: "why is it not followign the style gudieance i asked for"). A 20 px
  strip as wide as the words holds a 4 px line in the kind's colour, broken by a chip naming the kind whole
  (600 11px/16px), centred and kept within the text at its edges. Pointed at or chosen, the chip and the words take
  the highlight. Lanes stack narrowest first where marks, chips included, would meet. One renderer and one style
  for statements, annotations and the editor (`theme/base/marks.css`). A statement's mark reads as its card: its number
  across the document, then its kind (corrected on 25 Nov against Daniel's page); "Statement n" where no kind is
  known. A conclusion draws no mark of its own: its premises' marks stand for it, as in his page. Labels stay as
  their source gives them. The lanes' room is one line spacing for the whole part, not per line as Daniel's.
- **Connected competency questions.** A question counts where its `test_data` example's source is a version or a
  segment of the document; nothing is inferred (`DocumentQuestions`, `GET …/documents/{document}/questions`). Each
  opens its item, and its example's source opens that version at its part. The read fails on its own, in the row.
- **Detail level.** The page starts in Essentials, as this spec says; a line chosen from its words keeps its fold.
- **Entity marks on exact words** (#256, 30 Nov; Johannes, 30 Nov 03:32: "no exact entities for entitätenannotaion
  ticked"). An entity's mark stands on the words of a record that gives them: one that holds a mention (`mentions`),
  an entity's own record (it describes only entities of the view's groups), or, where the view names `word_links`, a
  record of evidence alone. The words go to the one entity the record reaches by a link that gives words; a record
  that reaches several gives none. `word_links` lists those of `entity_links` that say whose words a record carries
  (RG: `fco:attestsEntity`), as against those that only tie evidence to a claim (`fco:evidencesEntity`); without it,
  a record of evidence alone gives no words. A claim keeps its words. With the marks on and no entity's words in the
  data, the page says so (`regestEntities.ts`, `abox_view.py`).
- **A claim names a mention** (fco 0.12.0; regest-view-mentions, 9 Dec, built provisionally, awaiting acceptance).
  The view's `mention_path` names the properties from a mention to its entity (RG: `fco:refersToEntityAttestation`,
  then `fco:attestsEntity`), over every statement of the results that read with that view. A claim's value with
  that path reads as the entity: the card names the person, place or benefice, the Technical level shows the
  mention's words beside it, and the entity's card lists the claim. A value without the path, as in results written
  against an older version, reads as written; a path that ends at two entities is not followed. `mention_successor`
  (RG: `fcx:supersededBy`) reads a mention given to another entity at its last successor, as Daniel's viewer does
  (`mentionEntities`).
- **Review status on the card.** `statements.status` names the property of a statement's status and the statuses
  left unmarked (RG: `fcx:hasStatus`, `fcx:candidate`). The head of a statement that reads as a card shows any other
  status the data gives, once; one without a card keeps it among its rows.
  The view derives none: it shows what D serves, so a derived status shows once D serves the project's derived
  graph (`statementStatus`, `StatusMark`).
- **An entity's kind can be a property** (fco 0.12: an entity is an `fco:EntityProxy` with `fco:claimedKind`;
  view-claims-on-mentions, 16 Dec, built provisionally, awaiting acceptance). The view's `kind_properties` names
  the properties that state an individual's kind besides its classes (RG: `fco:claimedKind`). Where the data states
  such a kind, D serves the stated kinds as the individual's classes in place of its types, and no rows, as it does
  `rdf:type`: every place the view asks for a class (entity groups, colours, role words, evidence, the kind named
  beside a value) reads the kind, and a record class such as `fco:EntityProxy` is not named beside it, as Daniel's
  viewer names the kind and falls back to "entity proxy" only where none is claimed. The type stays in the triples
  at the Technical level. Without the field, or for data that states no such kind, an individual has its classes,
  as before (`regest_view.py` `_Pool`). A reading round reads the same profile field: a stated kind is among the
  entity's classes when the round sorts its units and offers the error types attached to a kind
  (`reading_units.py` `UnitShapes.kinds`), so an entity of the new release is offered its kind's error types.
- **A text cites its date and archive** (rgo 0.17, rule 2.9; regest-header-citation, 9 Dec, built provisionally,
  awaiting acceptance). `texts.citation_path` names the properties from a text to what it cites its content by (RG:
  `rgo:hasSourceCitation`). A text's head reads its own `date` and `archive` rows, then those of each individual the
  path reaches in its part's statements, so a text of the older shape reads as before. As Daniel's viewer
  (`date_groups`), the dates come in one group per holder, the text and then each citation in natural order: a
  group's days are alternatives ("or"), the groups are listed, and the regest's years count every one; each archive
  reference shows once. Daniel's preference for terminal dates within one holder is not taken over (it would need a
  profile field for the date role). The path is followed by the view's one path follower, which `mention_path` uses
  too, there with a single value at each step (`pathEnds`, `partFacts`, `TextFacts.dates`). The seed test
  `test_rg_view_admission.py` judges RG's profile as the merge admission (DV-3) does, before and after a targeted seed.

## As built: package 4, shared surfaces and cutover (2026-11-25)

- **One reading (I1).** Documents shows DMW's own reader and nothing else: the framed project page, its switch, its
  render control and auto-render, and the frame bridge (term, statement and height messages) are removed with
  `features/presentation/`. The start route `POST /projects/{p}/document-presentations` and `DocumentPresentations`
  lost their last consumer and are removed too. The purpose `present_documents` stays in DMW's process vocabulary,
  which recorded Workflow versions name.
- **Result, Review and Run (I5).** They already read through the shared reader: `ABoxView` draws
  `TextWithStatements`, the reader Documents uses, for a recorded result (`ResultView`), a review step
  (`AcceptVitaStep`, `AcceptResultStep`), a Run's unrecorded statements (`InstanceDataOutput`) and an assembled vita
  (`BatchVitaPage`). No second reading path was left to move.
- **Historic pages (I1, I4).** A page a tool recorded (`html_page`) opens from the output entry of its Run, in a tab of
  its own, under the page route's sandboxing policy (`GET /threads/{t}/entries/{n}/html-page`). Before, only the framed
  page opened one. The Runs, their outputs and the version history they pin stay.
- **RG.** "Render the regests", its step, the tool `render_regests` and Daniel's carried viewer (`hosted-sources/`)
  left RG's seed, which retires the three items. The targeted seed `server/seed/rg/render-retirement` removes them from
  a deployed RG project alone, as its own load, because the tool's removal waits for a second curator (R-2). It
  leaves the project's hosted source and the Runs that read it. `view-profile` names the view item's version the
  7 Nov load left live, so RG's current view item can follow.
- **Themes.** The reader draws a kind's colour as the theme can: mark lines and a card's leading edge mix toward the
  theme's text where it is dark (`--app-mark-stroke`), and a filled kind chip is a fifth darker. With RG's colours,
  text keeps at least 4.5:1 and lines and edges at least 3:1 in light, dark, retro and neon. Text in the accent
  (links, Markdown links, a sidebar row's hover) reads in `--app-link-color`, which each theme takes from its accent;
  retro draws it darker, as its accent fills controls with dark labels, and its primary controls' gradients stay light
  enough for those labels.
- **Open.** A view item may declare any colour. Nothing checks yet that a declared colour holds these ratios; RG's do.
