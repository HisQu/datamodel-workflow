# Daniel's import into RG: a targeted seed (built provisionally, awaiting acceptance)

Johannes, 9 Dec 16:40: "Daniel added the dmw exampels that were good and added them in, we
should ue those as few shot examples going forward -> and he udpated the ontology -> added a lot
of shacl shpaes. […] can you pls do this import step again and make sure daniel can do these
thigns in the future himself, deprecate the old examples?"

This seed takes RG to Daniel Motz's files at HisQu/Ontology-Development `core@a2a083d5`
(the newest `core` when it was pinned; the module files are the same as at `d09c2c8a`). It
moves a project that holds the versions `../rg-stack-upgrade` leaves, and nothing else: load
that one first. Every item it moves is named in `seed.json` by the version the project must
hold before it (new items by `null`), so it never overwrites a version someone made on the
server. It is loaded as one change set, for a curator to review and merge.

Its items are what DMW's import makes of these files (`upstream_items.new_pinned_item`,
`with_upstream_file`, the item codec), each with a pin in "Upstream ontology modules" that names
the commit, the file's SHA-256, the stored item's SHA-256 and the licence (the repository's
LICENSE: CC BY-NC-ND 4.0; Daniel's permission for DMW is recorded in that artifact's
description). So the next import, run by a curator in DMW (below), moves all of them.

## What it moves

1. **Worked vitae** (`items/few-shot-examples`): Daniel's corrected DMW runs
   `src/ontology/mockup/dmw/RG_II_07996.ttl`, `RG_V_01099.ttl` and `RG_V_01928.ttl` (the
   corrected `.ttl`, not `.original.ttl`, as his README there says), each a pinned few-shot
   example. Its output is the file unchanged; its input is the head and the regests the run read,
   verbatim as the file quotes them (`c4o:hasContent`). That is the DMW corpus's text, with two
   exceptions: RG V 01928 holds only the head and regest 9, which is what that run read, and
   RG V 01099's file writes the corpus's "Bonifatii [IX.]" as "Bonifatii IX.". Each names its
   entry as its source (`document-records.json`: the digest of the corpus's whole entry, from the
   RG_data commit `source_commit` names, renewed by `seed/rg/document_records.py --records`).
   This seed loads no corpus, so the load maps each record onto RG's corpus on the server, by
   key and that digest, and fails naming the key if the corpus lacks that text. Each is tagged `upstream:github.com/hisqu/ontology-development`, as
   an import tags every example it pins from his repository. The three Workflows that use
   worked vitae first run **Select similar worked vitae**: the library's "Select similar
   examples", with its eligible step narrowed to that tag and its rank step keeping two. Their
   step takes those two into its prompt: the closest by the corpus vectors, never the entry's
   own (a ranking leaves out the entry's document). A run Daniel pins later joins the pool.
   *Needs "Embed the corpus" on RG's corpus:* without its vectors the ranking returns none and
   says so, and the step works from the extraction profile alone. The skill `rg-worked-vitae`
   says how to use them.
2. **Retired** (`seed.json` `retired`): the earlier worked vitae, whose versions stay in the
   project's history: Daniel's mockups RG III 01482 and RG VI 02029, the demo's RG III 01482,
   RG VI 02029 and RG IX 00185. *Provisional:* Johannes may keep Daniel's constructed
   III 01482 / VI 02029 (and IX 00185). To keep them, delete their lines from `retired`
   before the load; after a merge, a curator brings them back from the history in one change
   set. The skill no longer names them either way.
3. **Shapes** (`items/shapes`): `src/shapes/extraction-shapes.ttl`, one shape per checkable
   rule of the extraction profile, checked with OWL 2 RL (Daniel's D-9), with
   `es:StatusIsDerived` judging the data as recorded (`recorded_shapes`, checks.md DR-3).
4. **Derivation rules** (`items/derivation-rules`): `src/rules/*.rq`, named by their files so
   they run in upstream's order (the status first, then what reads it).
5. **The extraction profile** (Daniel's D-5): RG's profile artifact takes
   `src/guide/extraction.md` and its pin, and RG's bindings name it by the role
   `extraction_profile`. It is not bound to `annotation_guideline`: "Build the annotation
   guideline" rewrites that role's item, which would overwrite Daniel's file and stop the next
   import. The skill `rg-extraction-profile` bundles the profile by that role, so it reads each
   version an import moves the profile to, and is rewritten to the new terms (proxies, mentions in a claim's slots, coreferent mentions, dates on source citations,
   nothing derived written); the three steps and Workflows that pin the two skills move with
   them (`demo-items`, as `../rg-stack-upgrade` layers them).
6. **RG's conventions**: the rules the profile changed, which `../rg-stack-upgrade` left for
   this step: no recorded `fcx:hasStatus` (rule 2.17; `es:StatusIsDerived` refuses it), a
   claim's participants, roles and benefices are mentions (rule 5.10), a person in an act is
   `rgo:grantee` or `rgo:predecessor` with `rgo:concernsBenefice` (rule 4.5), one attestation
   per entity and vita (rule 5.2), proxies and coreferent mentions, nothing derived written.
7. **RG's test data**, for Daniel's shapes: "eo" in the fictional petitions is a coreferent
   mention (rule 2.8); the regest with a stated date expects two refusals, RG's own date shapes'
   and Daniel's `es:NoStatedDate`, which say the same; the unsourced claim's head lies in a vita,
   so only the claim's missing source fails.

## What Daniel does himself next time

He needs a curator's rights in RG. In RG's **Data model** page, beside the pinned modules, he
types `core` (or pastes the link to his release commit) and presses **Check for a new
version**; or he starts **Workflows → "Import pinned upstream files"**. The Run's start page
opens with:

- **Repository link or branch**: `core`, or the link to the release commit.
- **Files to pin** (only for files DMW does not follow yet), one per line:
  `src/shapes/more-shapes.ttl as shapes`, `src/rules/new-rule.rq as rule`,
  `src/guide/other.md as guide`, `src/ontology/new.ttl as module`, or a new worked vita:
  `src/ontology/mockup/dmw/RG_X_00001.ttl as example for 11000001` (the RG entry's key).
- **Items to retire**, one item ID per line: the examples, shapes, rules or modules the new
  files replace.

A new worked vita gets his repository's tag, so the ranking considers it from the merge on. What a
curator changes beside a pinned file (a shapes graph's name or inference, an example's tags)
stays through the next import; an edit to the file part itself stops it, and goes to his
repository instead.

The Run reads every pinned file at that version, and proposes one change set: each pinned item
whose file changed, the new items, the retired ones and the pins. It runs the checks, and the
change set waits in **Reviews**, where he sees every item it changes; a curator merges it there.
A skill folder of his repository is adopted the same way, with **Skill folder** instead. New
shapes drafted in DMW ("Draft shapes") go into an item of their own, never into his pinned
graph: changes to his files go to his repository.

## RG's checks after this seed

`tests/seed/test_rg_checks.py` (`daniels-import`): RG's model checks, as a change set runs
them, after `../rg-stack-upgrade` and this seed loaded. They need a DMW whose checks apply
property chains (checks.md, step 2): Daniel's shapes read `fco:hasCoherenceContext`, which
RGO derives by the chain `fco:hasSource ∘ rgo:belongsToVita`; without it each attestation
fails rule 5.2. Load the seed only on a server at the commit that added that, or later.

Load it into one project by its ID, after `seed-rg-stack-upgrade`:

```
just deploy-load https://<domain> seed-rg-daniel-import <email> <RG project ID>
```
