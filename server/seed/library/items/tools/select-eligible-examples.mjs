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
// input_labels = {"abox_examples" = "Beispiele für Instanzdaten", "annotation_sets" = "Annotationssätze", "modelling_examples" = "Modellierungsbeispiele"}
// input_descriptions = {"abox_examples" = "Die angenommenen Few-Shot-Beispiele für Instanzdaten.", "annotation_sets" = "Die angenommenen Annotationssätze.", "modelling_examples" = "Die angenommenen Few-Shot-Beispiele für die Modellierung."}
// setting_labels = {"pool" = "Beispielbestand"}
// setting_descriptions = {"pool" = "Aus welchen angenommenen Ergebnissen die Beispiele kommen."}
// output_labels = {"candidates" = "Kandidaten"}
// output_descriptions = {"candidates" = "Die Beispiele des Bestands, jedes in seiner genauen Version, zum Ordnen."}
//
// [inputs.abox_examples]
// label = "Instance data examples"
// accepts = ["text_units"]
// required = false
// description = "The accepted few-shot examples for instance data."
//
// [inputs.annotation_sets]
// label = "Annotation sets"
// accepts = ["text_units"]
// required = false
// description = "The accepted annotation sets."
//
// [inputs.modelling_examples]
// label = "Modelling examples"
// accepts = ["text_units"]
// required = false
// description = "The accepted few-shot examples for modelling."
//
// [parameters.pool]
// label = "Example pool"
// type = "enum"
// values = ["annotation", "modelling", "abox"]
// default = "modelling"
// description = "Which accepted results the examples come from."
//
// [outputs.candidates]
// label = "Candidates"
// kind = "item_refs"
// description = "The pool's examples, each at its exact version, for ranking."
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
