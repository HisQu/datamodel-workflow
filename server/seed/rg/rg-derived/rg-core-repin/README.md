# RG core repin: a targeted seed

Johannes, 3 Nov 2026, 15:29: "make sure the ontology is pinned to the newest version (we just
ran the workflow that was created here and it told us no date time is in, and Daniel said that
was one of the latest changes in the core branch) i want to make sure the newest ontology can
actually be used."

**30 Nov 2026, the record.** The seed names every upstream module and the pins artifact again, each at the version live RG held before the RGO 0.11.0 load, so it moves no project that holds anything else. The RG seed's history (`history/06-live-repins.json`) records live's five repins below (the 3 Nov one too) with the files they loaded, live's own merge comments and acknowledgement notes, and, for the 0.10.1 and 0.11.0 merges, which acknowledged 13 and 20 conflicts, the findings at levels conflict and check of the conflict check each acknowledgement names; the other three merges acknowledged none. A fresh RG load replays them and acknowledges a conflict only if that check showed it, by kind, term and item; a new item or term stops it for a curator (change_set_replay.py). The fresh replay can grade a shown check as a conflict, as it does for rgo:ProvisionEvent in the history's older label list and guideline. A full load into live RG replays none of them: live holds their items at their own or later versions, so none writes anything, and the load report names those it is past (history_versions.py). Known gap (provisional, 30 Nov): RG's histories 01 to 05 and the library's were recorded before records named their conflicts, so their replays still acknowledge any conflict with the recorded reason.

**27 Nov 2026, RGO 0.11.0.** Johannes, 14:48: "0.11.0 is now also up can you update once more?" Daniel released RGO 0.11.0 at `core@7aeaad70`: `rgo_events` adds 14 terms (conferral, exchange, collation, confirmation and mandate events, delegated authority and their roles), no line removed; `rgo_core` changes only its version lines. The seed moves both items and the pins artifact from the 0.10.1 state.

**27 Nov 2026, RGO 0.10.1.** Johannes, 14:34, before a test with Daniel: "check if he pushed any update and then make the update once mor yourself". Daniel released RGO 0.10.1 at `core@85f765b5`; `rgo_core` adds `withinInstitution`, `rgo_events` adds 20 terms (offices, benefices, joint benefice value); nothing removed or deprecated; FCO, FCX, bibliography and geography byte-identical. The seed moves `upstream-rgo-core.ttl`, `upstream-rgo-events.ttl` and the pins artifact from the FCO 0.8.1 state.

**26 Nov 2026, RGO 0.7.0.** Johannes, 14:36: "can you just do the update for me i want to work with daniel and nico on this and have the new ontology available NOW like asap". The seed now moves RG from `core@c73ab706` to Daniel's RGO 0.7.0 release commit `core@531e7be6`: `rgo_core` (+64 lines, version 0.7.0) and `rgo_events` (+119 lines) only add terms; FCO, FCX, RGO's bibliography and geography files are byte-identical; the pins artifact names the new commit for all six. Loaded into live RG (`01a18638-ca3a-…`) the same day: "0 added, 3 replaced", change set `01a21816-5bf8-…`, merged; a rerun finds "3 already there". Below is the 3 Nov text.

**26 Nov 2026, FCO 0.8.1.** Daniel released FCO 0.8.1 at `core@dde1583b` (two scope notes on the consolidation steps, version line); the seed now moves `upstream-fco.ttl` and the pins artifact from the RGO 0.7.0 state to it. Loaded into live RG: "0 added, 2 replaced", change set `01a2182f-c3fb-…`, merged; rerun "2 already there".

This seed moves a server's RG project from the modules RG shipped at `core@946e76d4` to the RG
seed's current ones, and nothing else. It holds no file of its own: `seed.json` names RG's
module items and its "Upstream ontology modules" artifact in `../items` and `../../items`,
each with the version (Git blob) the project must hold now, so the load never overwrites a
version someone made on the server; it stops before writing anything if one differs.

- Daniel Motz's six modules at HisQu/Ontology-Development `core@c73ab706`, `core`'s head
  (F158): FCX's and RGO's definition texts change (`fcx:statedDate`, `fcx:contentDate`, the
  non-obstance clause); no term is added, removed, renamed or retyped.
- **W3C OWL-Time**, new (`upstream-owl-time.ttl`): FCX writes its date records in it
  (`fcx:dateRecord` to a `time:GeneralDateTimeDescription` with `time:hasTRS`, `time:year`,
  `time:month`, `time:day`, `time:unitType`) but does not import it, and DMW follows no
  `owl:imports` (content D-8). Without the module those terms are declared nowhere, so no
  extraction is offered them: a Run wrote a date record with its role and original
  expression, but no date. The pin is `rdf/time.ttl` of w3c/sdw-time at `dfe369f0`, the file
  http://www.w3.org/2006/time serves (CC BY 4.0), not the editors' draft.
- The pins artifact names all seven.

It merges under one curator's curation.

Load it into one project by its ID (a server may hold two projects named "RG"):

```
just deploy-load https://<domain> seed-rg-core-repin <email> <RG project ID>
```

Run again, it finds its own versions and changes nothing. On a project where any of these
items is at another version it stops with "nothing was loaded" and names each one.
