// Fictional Workflows for `check-graph-ports.mjs` that no seed has: the browser check serves
// them in place of a stored Workflow version, built from the demo seed's step versions
// (`just seed-example-register`), so the page reads real steps and draws them as it would a stored one.

/** The demo seed's "Annotate the entry for modelling" and "Propose the model change". */
const ANNOTATE = "01a153ae-35c1-736a-b530-cd909e4d4621@9a7d4b625c74b1f7b0d7dde2a24b27c3c529a7be";
const PROPOSE = "01a153ae-35c1-736a-b530-cd938d9a4980@6db8e383a93cf79a8ce6ab1edc149564de8de8f3";

/**
 * `dense-32` (review round 2, R1 and R2): Annotate, then 31 Propose steps that each bind
 * both inputs to Annotate's result and answer. Every Propose after the first is reached by
 * two edges that skip steps: 60 lanes under the row, and as many runs beside the cards.
 */
function dense(count) {
  const steps = [{ key: "s0", role: "main", step: ANNOTATE, start: "automatic", input_bindings: {} }];
  for (let index = 1; index < count; index += 1) {
    steps.push({
      key: `s${String(index)}`,
      role: "main",
      step: PROPOSE,
      start: "automatic",
      input_bindings: {
        annotations: { from_step: "s0", part: "result" },
        review_comment: { from_step: "s0", part: "answer" },
      },
    });
  }
  return {
    kind: "workflow",
    name: `Dense fixture: ${String(count)} steps`,
    description: "A fictional Workflow for the graph check.",
    structure: { kind: "sequence" },
    steps,
    exports: {},
    derived_from: null,
  };
}

export const GRAPH_FIXTURES = {
  "dense-32": { reference: "01a153ae-35c1-736a-b530-00000000d332@" + "d3".repeat(20), definition: () => dense(32) },
};

/** The item response the server would give for a fixture (`GET /content/items/{ref}`). */
export function fixtureItem(fixture) {
  const definition = fixture.definition();
  return {
    reference: fixture.reference,
    kind: "workflow",
    name: definition.name,
    rdf: null,
    competency_question: null,
    few_shot_example: null,
    definition,
    made_by: null,
  };
}
