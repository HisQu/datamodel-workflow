<!-- dmw-skill/1 -->
<!-- item_id: 01a15d32-8da9-7427-9015-c3e6025a6631 -->
<!-- name: verification-creator -->
<!-- description: Turn a rule the data, ontology or process should keep into a SHACL shape or competency question, and prove it on a failing case first. -->
<!-- file: references/modelling-conventions.md = artifact role:ontology_conventions -->

# Verification creator

Use this skill when someone states a rule that should hold on every change set ("every grant names its issuer", "warn when a step proposes terms without candidates", "the model must answer which offices a person held") and wants it checked. A check that has never failed proves nothing. Before you hand it over, show that it finds the one bad case you built and passes the good one.

## Choose the kind of check

| The rule is about | Write | `graph` |
|---|---|---|
| the form of data or terms: a required property, a datatype, a count, a class, a value from a list | a SHACL shape in a shapes item | `model` (the default) |
| whether the model can answer a question | a competency question with its expected result | `model` |
| process items: names, pins, bindings, what steps read and propose | a shape or a question over the process graph | `process` |
| a computation no query can express (counting over source text, comparing files) | not a check: a tool; stop and say so | |

Prefer SHACL Core (`sh:path`, `sh:minCount`, `sh:maxCount`, `sh:class`, `sh:datatype`, `sh:in`, `sh:pattern`) to SPARQL constraints. Use a SPARQL constraint only when Core cannot say it. A SPARQL constraint takes its severity from its shape, so a warning needs a shape of its own.

## Tools

| Tool | Use it to |
|---|---|
| `find_process_items` | find existing shapes and questions (`kinds: ["shapes", "competency_question"]`) |
| `read_competency_questions` | read questions by tags or text; `include_sparql` only for the ones you extend |
| `search_ontology_terms`, `read_term_cards`, `find_term_usage` | read the classes and properties the check targets, and the shapes already on them |
| `read_process_graph` | for process checks: the triples about one example item (`about`) |
| `propose_change_set` | propose the check, then add commits to the same change set |
| `run_checks` | run every check on the change set's head and read the findings |

## Steps

1. **State the rule** in one sentence: what must hold, for which class, property or item kind, and its severity. A violation blocks the merge until a curator acknowledges it; a warning never blocks. If the scope or severity is unclear, ask one question and stop.
2. **Look for an existing check.** Search shapes and questions with the rule's words and read the closest. If a shapes item of the same concern exists, extend it in a new version. If the rule exists already, say where and stop.
3. **Read the targets.** Look up every class and property the check names. For a process check, read the triples about one item the rule applies to. Use only IRIs you have read in a result.
4. **Write the check.**
   - A shape: one node shape per rule, on the narrowest target; an `sh:message` that names the rule and what to fix; a comment line with the rule's sentence. Mint shape IRIs in the namespace `references/modelling-conventions.md` names for this project. Only DMW's own library mints under `https://w3id.org/hisqu/dmw/`.
   - A question: `question` (one sentence ending in "?"), `sparql` (`SELECT` or `ASK`), the `expected_result` the merged model must give (`solutions` with its rows, `at_least_one_solution`, or `boolean`), an `example_answer` and `tags`.
5. **Build the cases.** The smallest data that breaks the rule exactly once, and the smallest that keeps it: for example a fictional few-shot example, or a fictional ontology module with one class lacking the property and one having it. Use fictional names only, and say "test fixture" in each fixture's name and description. A competency question's failing case is a fixture under which the expected result does not hold.
6. **Prove it.** Propose one change set with the check and both cases. Call `run_checks`. The report must show exactly one finding from the new check, on the bad case, and none on the good case. If it shows none, more than one, or a finding on the good case, fix the check, add a commit and run the checks again. Never weaken the bad case to make the check pass.
7. **Clean up.** Add a commit that removes every fixture and restores anything you changed for it. Call `run_checks` again. The new check now runs on the real content: list any findings it reports there for the curator.
8. **Answer:** the rule; the check's kind, IRI or question; both check runs and what each showed; the findings on real content; and that the check applies, after a merge, to every later change set of this project and of the projects that pin it.

## Rules

- One rule per shape or question.
- A check reports; it never changes data.
- If the step does not allow the item kinds you need (the check's kind and the fixture's), say which and stop.
- A project does not change a library's checks; it proposes the change in the library, or adds its own shapes with `graph: process`.
- Your answer is the change set's record, since this turn is its origin: give the rule's sentence and both check-run results, so a reviewer sees the check failed before it passed.
