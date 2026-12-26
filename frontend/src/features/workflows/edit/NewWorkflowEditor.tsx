import { useState } from "react";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import { newItemId } from "../../../shared/references/itemIds";
import type { AuthoringOptions } from "../../processAuthoring";
import { useUserPreferences } from "../../profile";
import { EMPTY_PROCESS_CATALOGUE } from "../data/processCatalogue";
import WorkflowEditor, { type WorkflowBase } from "./WorkflowEditor";

const EMPTY_WORKFLOW: WorkflowContent = {
  kind: "workflow",
  name: "",
  description: "",
  structure: { kind: "sequence" },
  steps: [],
  exports: {},
  derived_from: null,
};

/** The graph editor on a new, empty Workflow (F113), on its own page and in the preparation of "New …" (F37). */
export default function NewWorkflowEditor({ projectId, options }: { projectId: string; options: AuthoringOptions }) {
  const density = useUserPreferences().preferences.workflowGraphDensity;
  const [base] = useState<WorkflowBase>(() => ({ reference: null, itemId: newItemId(), content: EMPTY_WORKFLOW }));
  return (
    <WorkflowEditor
      projectId={projectId}
      base={base}
      catalogue={EMPTY_PROCESS_CATALOGUE}
      options={options}
      density={density}
    />
  );
}
