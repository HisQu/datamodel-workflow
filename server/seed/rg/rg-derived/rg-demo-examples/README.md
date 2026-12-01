# RG demo examples: a demo shortcut

Johannes, 3 Nov 2026, 13:53: "this is only for a demo, and that it is sufficient for now (I know
it is a shortcut) to just hard code those examples for a set of demo workflows. For the demo
workflows, use always these three examples."

This seed is loaded into the RG project after RG itself (`just seed-rg-demo <email>`; on a
deployed server `just deploy-load https://<domain> seed-rg-demo <email>`). It only adds its
items: no corpus, no history, no library pin. It holds:

- **Three few-shot examples**, tagged `demo`, so no ranked pool of the library reads them:
  Daniel Motz's worked vitae RG III 01482, RG VI 02029 and RG IX 00185
  (HisQu/Ontology-Development `core@c73ab706`, `src/ontology/mockup/`, CC BY 4.0), each with
  its entry's text (RG_data `b5b325e8`). Each example's notes name its file, its SHA-256 and
  what was changed.
- **"Extract instance data with Daniel's worked vitae (demo)"**, derived from the library's
  "Extract instance data from the entry": no example is pinned in its prompt. It requests
  RG's skill **"rg-worked-vitae"**, which names exactly the three vitae above and has the agent
  find them with `find_process_items` and read the closest with `read_process_item`, never a
  mockup (Johannes, 3 Nov 18:44: "not hard dump"). The skill also says to write only FCO, FCX,
  RGO, OWL-Time and PROV, to leave out what RGO has no term for, and to name a petitioner only where
  the regest does. Its guideline is RG's modelling conventions
  (role `ontology_conventions`): they say how a regest's date is written in OWL-Time (rule
  2.9). Measured on 4 Nov against the pinned route on two entries: the same claims, dates and
  passages, with fewer input tokens.
- **RG's skill "rg-extraction-profile"** and its reference, the artifact "Extraction profile for
  the Repertorium Germanicum": the skill says how to extract an entry (the goal, the rules the
  checks enforce, where judgment is wanted, an invented example, a check of the draft before
  submitting); the reference is the full
  profile, unchanged from HisQu/Ontology-Development `core@5fbe063`, `src/guide/extraction.md`,
  read on demand (Johannes, 1 Dec 05:12: "condense it woutout loosing functionality"). A server
  moves by `../rg-extraction-skill`, with point 5 of "rg-worked-vitae", which keeps every
  mention, and the Workflow below.
- **"Extract a regest's instance data with the extraction profile"** ("Instanzdaten eines
  Regests mit dem Extraktionsprofil gewinnen"), derived from the demo Extraction below
  (Johannes, 30 Nov 14:36 and 1 Dec 04:36): the same steps, except its own extract step,
  "Extract instance data with the extraction profile", derived from the demo's, which requests
  both "rg-extraction-profile" and "rg-worked-vitae". It has agent instructions of its own, the
  prompt "Extract an RG entry in a checked draft": read the skills, write the draft file a few
  statements at a time, check it, correct the lines named, submit, and continue a draft an
  earlier turn left (threads.md T-3b). A server moves by `../rg-extraction-draft`.
- **"Extract a regest's instance data (demo)"** ("Instanzdaten eines Regests gewinnen
  (Demo)", the ABox demo), derived from the library's "Extraction: extract a unit's instance
  data" and "Extraction: extract instance data": select the slice, extract with the demo step,
  check, then one human stop, "Accept the knowledge data", bound to the extraction's result in
  the same Run. No ranking and no separate review: the curator accepts, rejects with a reason,
  or talks with the agent, in the regest view.
- **"Model a new regest entry (demo)"** ("Einen neuen Regesteneintrag modellieren (Demo)", the
  TBox demo), derived from the library's "Modelling mode: annotate and model": the entry and the
  research intent on the start form; annotate, the questions drafted and consolidated, term
  candidates, the slice, the proposed model change, its coverage and checks, all in one change
  set; then one person step, **"Review the change (demo)"** (`steps/review-the-change-demo.json`,
  derived from the library's "Review the change"), which shows the change set, the annotations,
  their check and the questions' flags, and merges (Johannes, 4 Nov 06:51). Without "Match
  equivalent terms" (it needs the embedding LLM on the PC) and "Select similar examples" (RG has
  no modelling examples).

The ranked path stays as the library has it. A Run on one of the three vitae also shows that
vita's own example; the ranked path leaves it out (V-7), this shortcut does not.

## What was adjusted

- **RG III 01482 and RG VI 02029:** none; the triples are Daniel's, stored as canonical Turtle,
  with the inputs F158 prepared (III: the whole entry; VI: the file's own fragment texts, as
  it encodes one joint petition of a long vita).
- **RG IX 00185:** its claims used a provisional profile (`rgx:` at `example.org`, reified
  `rdf:Statement`s), outside the bound model and clashing with RG's own `rgx:` prefix. They
  now follow RG III 01482's pattern, one `fco:Factoid` asserting an RGO state or event:
  - rector: `rgo:BeneficeHoldingState`, Andreas in the role of the benefice;
  - benefice and church: `rgo:attachedToInstitution`, `rgo:locatedIn` and `rgo:inDiocese` on
    the entities, as RG III 01482 does; the separate "church context" claim went;
  - the mandate: `rgo:ProvisionEvent` acknowledging the vacancy, Johannes in the role of the
    benefice; no title state, as the provision is prescribed, not executed;
  - the vacancy, the priest and the value: the RGO terms the profile already wrapped;
  - left out, as the model has no term: Andreas's 82nd year of life and his pension of 28 fl.;
  - the expedition date stays only the regest's date record, as the conventions say;
  - as the conventions ask and III 01482 does: a 0-based position selector beside each quote
    (Daniel's file had quotes only), and an entity evidence set per attested entity, which the
    claims use;
  - the input is the entry's head and regest; its last line (the bull at the Camera) is not
    encoded, so it is left out.

Checked (F163): consistent under OWL 2 RL with RG's model, no shapes violation; two warnings
"a provision names who petitioned for it" (III and IX), where the mockups name no petitioner.
`tests/seed/test_rg_demo_examples.py` keeps the rest.
