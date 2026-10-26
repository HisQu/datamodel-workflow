import { useCallback, useState } from "react";
import { listWorkflows } from "../../../api/content/workflowsApi";
import { useLoad } from "../../../shared/loading/useLoad";
import { useCorpusSelection } from "../corpus/corpusSelectionContext";
import { corpusTargetDraft, importTargetOf, type ImportTarget, type SegmentationTemplateName } from "./corpusImport";

/** The corpus an import goes into, as both import forms choose it (CorpusTargetFields). */
export function useCorpusTarget(projectId: string, template: SegmentationTemplateName) {
  const { corpora, selectedCorpus, selectCorpus, reloadCorpora } = useCorpusSelection();
  const existingCorpora = corpora?.status === "loaded" ? corpora.value : [];
  const [draft, setDraft] = useState(() => corpusTargetDraft(selectedCorpus?.corpusId ?? null, template));
  const [segmentationInvalid, setSegmentationInvalid] = useState(false);
  return {
    draft,
    setDraft,
    reloadCorpora,
    fields: { draft, onChange: setDraft, corpora: existingCorpora, segmentationInvalid },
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

/** The project's Workflows that read the bound source version (content.md D-18), and the one chosen: the first unless the person picks another. */
export function useUpdateWorkflow(projectId: string) {
  const load = useCallback(async (signal: AbortSignal) => (await listWorkflows(projectId, null, signal)).workflows.filter((workflow) => workflow.readsSourceVersion), [projectId]);
  const loaded = useLoad(load);
  const [choice, setChoice] = useState("");
  const candidates = loaded.state.status === "loaded" ? loaded.state.value : [];
  const workflow = candidates.find((candidate) => candidate.reference === choice)?.reference ?? candidates[0]?.reference ?? null;
  return { loaded, candidates, workflow, choose: setChoice, missing: loaded.state.status === "loaded" && workflow === null };
}

export type UpdateWorkflowChoice = ReturnType<typeof useUpdateWorkflow>;
