// Spec: Johannes, 4 Nov 15:36 (the start's text inputs as the starter's message), Sol r1 S1: a start's values are
// labelled by the declarations of the exact Workflow version that start named. A fork onto a newer content version
// keeps its parent's first entry while listing the Workflow's newer version, whose inputs may be labelled, keyed or
// typed differently: those never label the parent's start.
import { expect, it } from "vitest";
import type { WorkflowSummary } from "../../../api/content/workflowsApi";
import { literalType } from "../../../api/content/processTerms";
import { startInputsDeclared, startTextInputs } from "./startInputs";

const ITEM = "0192f0c6-0000-7000-8000-0000000000f1";
const STARTED_WITH = `${ITEM}@${"1".repeat(40)}`;
const NEWER = `${ITEM}@${"2".repeat(40)}`;

const listed = (reference: string, label: string): WorkflowSummary =>
  ({ reference, inputs: [{ name: "intent", destination: "propose.intent", label, accepts: [{ type: literalType("string") }], required: true }] }) as unknown as WorkflowSummary;

it("labels a start's text by the Workflow version the start named", () => {
  const declared = startInputsDeclared([listed(STARTED_WITH, "Forschungsanliegen")], STARTED_WITH);
  expect(startTextInputs({ "propose.intent": "Which persons…" }, declared)).toEqual([{ destination: "propose.intent", label: "Forschungsanliegen", text: "Which persons…" }]);
});

it("never labels a start by another version of its Workflow, such as a fork's newer one", () => {
  expect(startInputsDeclared([listed(NEWER, "Neue Frage")], STARTED_WITH)).toBeNull();
});
