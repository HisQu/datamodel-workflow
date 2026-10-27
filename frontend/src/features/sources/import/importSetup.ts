import { useCallback, useState } from "react";
import { builtInToolName } from "../../../api/content/processDefinitions";
import { readProcessItem } from "../../../api/content/processItemsApi";
import { listWorkflows, type WorkflowSummary } from "../../../api/content/workflowsApi";
import { toUiError } from "../../../errors/uiError";
import { useLoad } from "../../../shared/loading/useLoad";
import { hasNoContentYet } from "../../ontology/modelVersions";
import { useCorpusSelection } from "../corpus/corpusSelectionContext";
import { corpusTargetDraft, importTargetOf, type ImportTarget, type SegmentationTemplateName } from "./corpusImport";

/** The corpus an import goes into, as both import forms choose it (CorpusTargetFields). */
export function useCorpusTarget(projectId: string, template: SegmentationTemplateName) {
  const { corpora, selectedCorpus, selectCorpus, reloadCorpora } = useCorpusSelection();
  const existingCorpora = corpora?.status === "loaded" ? corpora.value : [];
  const [draft, setDraft] = useState(() => corpusTargetDraft(selectedCorpus?.corpusId ?? null, template));
  const [segmentationInvalid, setSegmentationInvalid] = useState(false);
  const isNew = !existingCorpora.some((candidate) => candidate.corpusId === draft.corpusId);
  return {
    draft,
    setDraft,
    reloadCorpora,
    fields: { draft, onChange: setDraft, corpora: existingCorpora, segmentationInvalid },
    /** A new corpus still needs its name: a reason the import can't start yet. */
    nameMissing: isNew && draft.newName.trim() === "",
    /** The checked target; `null` while incomplete or when the segmentation is no JSON object, which it marks. */
    target(): ImportTarget | null {
      const target = importTargetOf(draft, existingCorpora, projectId);
      setSegmentationInvalid(target === "invalidSegmentation");
      return target === "invalidSegmentation" ? null : target;
    },
    /** After an import, its corpus is shown and is the next import's target, not another new one. */
    imported(corpusId: string, nextTemplate: SegmentationTemplateName) {
      selectCorpus(corpusId);
      setDraft(corpusTargetDraft(corpusId, nextTemplate));
    },
  };
}

/**
 * The import Workflows (F16): the Workflows the project runs that read the bound source
 * version (content.md D-18), its own and those of the libraries it pins. A project without
 * content has none, which the form says beside its button. The chosen one is the first
 * unless the person picks another.
 */
export function useImportWorkflow(projectId: string) {
  const load = useCallback(async (signal: AbortSignal): Promise<readonly WorkflowSummary[]> => {
    try {
      return (await listWorkflows(projectId, null, signal)).workflows.filter((workflow) => workflow.readsSourceVersion);
    } catch (caught) {
      if (hasNoContentYet(toUiError(caught))) return [];
      throw caught;
    }
  }, [projectId]);
  const loaded = useLoad(load);
  const [choice, setChoice] = useState("");
  const candidates = loaded.state.status === "loaded" ? loaded.state.value : [];
  const workflow = candidates.find((candidate) => candidate.reference === choice) ?? candidates[0] ?? null;
  return { loaded, candidates, workflow, choose: setChoice };
}

export type ImportWorkflowChoice = ReturnType<typeof useImportWorkflow>;

/** Why the import can't run with this Workflow choice yet; `null` once one is chosen. */
export function workflowBlocker(choice: ImportWorkflowChoice): "workflowsLoading" | "workflowsFailed" | "noImportWorkflow" | null {
  switch (choice.loaded.state.status) {
    case "loaded":
      return choice.workflow === null ? "noImportWorkflow" : null;
    case "failed":
      return "workflowsFailed";
    case "loading":
      return "workflowsLoading";
  }
}

/** A tool an import Workflow's step runs: a tool item, or a built-in tool without a page. */
export interface ImportTool {
  readonly name: string;
  /** The tool's `VersionRef`, for its item page; `null` for a built-in tool. */
  readonly reference: string | null;
}

/** The tools the Workflow's own steps run, in step order, each once. */
export async function readImportTools(workflowReference: string, signal: AbortSignal): Promise<readonly ImportTool[]> {
  const workflow = await readProcessItem(workflowReference, signal);
  if (workflow.kind !== "workflow") return [];
  const steps = await Promise.all(
    workflow.workflow.steps.flatMap((use) => (use.kind === "step" ? [readProcessItem(use.step, signal)] : [])),
  );
  const references = [...new Set(steps.flatMap((step) => (step.kind === "step" && step.step.tool !== null ? [step.step.tool] : [])))];
  return Promise.all(references.map(async (reference): Promise<ImportTool> => {
    const builtIn = builtInToolName(reference);
    if (builtIn !== null) return { name: builtIn, reference: null };
    const tool = await readProcessItem(reference, signal);
    return { name: tool.kind === "tool" ? tool.tool.name : reference, reference };
  }));
}
