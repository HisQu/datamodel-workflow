// /// dmw-tool
// format = "dmw-tool/1"
// item_id = "01a19dc6-5c02-7034-89b2-e51e32ebc871"
// name = "select_eligible_examples"
// description = "Pass one pool's eligible examples on as ranking candidates, each by its exact version."
// runtime = "node"
// model_use = "none"
//
// [translations."de"]
// name = "select_eligible_examples"
// description = "Gibt die zulässigen Beispiele eines Bestands als Kandidaten für die Rangfolge weiter, jeweils in ihrer genauen Version."
//
// [inputs.abox_examples]
// accepts = ["text_units"]
// required = false
// description = "The accepted few-shot examples for instance data, as their source scope resolved them."
//
// [inputs.annotation_sets]
// accepts = ["text_units"]
// required = false
// description = "The accepted annotation sets, as their source scope resolved them."
//
// [inputs.modelling_examples]
// accepts = ["text_units"]
// required = false
// description = "The accepted few-shot examples for modelling, as their source scope resolved them."
//
// [parameters.pool]
// type = "enum"
// values = ["annotation", "modelling", "abox"]
// default = "modelling"
//
// [outputs.candidates]
// kind = "item_refs"
// description = "The pool's examples, in the order their scope gave them."
//
// [limits]
// timeout_seconds = 60
// memory_megabytes = 256
// output_megabytes = 4
// ///

// Which examples are eligible is decided once, where each source scope resolves: the
// server's example eligibility drops test data meant to fail, examples using retired terms
// and those older than the project's cut-off (vector-search.md V-7). This tool decides
// nothing: it picks the pool its parameter names and passes that pool's units on as
// references, so the ranking step can read their corpus vectors.
import { readRequest, writeResult } from "./dmw-tool-sdk.mjs";

const POOL_INPUTS = {
  annotation: "annotation_sets",
  modelling: "modelling_examples",
  abox: "abox_examples",
};

export function candidates(units) {
  return Array.from(units ?? [], (unit) => ({ ref: unit.unit, score: 0, refers_to: "item" }));
}

const { inputs, parameters } = await readRequest();
await writeResult({ candidates: candidates(inputs[POOL_INPUTS[parameters.pool]]) });
