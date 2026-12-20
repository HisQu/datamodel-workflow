import { useCallback, useState } from "react";
import type { ImportFileKind } from "../../../api/generated/problemCodes";
import { useEntryState } from "../../../shell/workspace";
import {
  placementsAt,
  type BoundDefinitions,
  type ProcessCatalogue,
  type ToolSummary,
  type WorkflowDefinition,
} from "../../../api/content/processDefinitions";
import { readUploadWorkflow } from "../../../api/content/hostingApi";
import { listProjectItems } from "../../../api/content/authoring/processAuthoringApi";
import { hasNoContentYet, listWorkflows, type WorkflowSummary } from "../../../api/content/workflowsApi";
import { readDmwLibraryState, type DmwLibraryState } from "../../../api/projectsApi";
import { toUiError } from "../../../errors/uiError";
import { useLoad, type LoadState } from "../../../shared/loading/useLoad";
import { useRefreshWhileVisible } from "../../../shared/loading/useRefreshWhileVisible";
import { useCorpusSelection } from "../corpus/corpusSelectionContext";
import { corpusTargetDraft, importTargetOf, type ImportTarget, type SegmentationTemplateName } from "./corpusImport";

/** What each import form gets from the import's preparation view (`ImportForms`). */
export interface ImportFormProps {
  readonly projectId: string;
  /** The corpus to import into first; `null` for the corpus worked in. */
  readonly corpusId: string | null;
  /** The server made the import's update Thread: the preparation turns into it (WA-12). */
  readonly onStarted: (threadId: string) => void;
}

/** Which import form a choice belongs to: each keeps its own on Back (`useEntryState`). */
export type ImportFormKind = "local" | "cloud";

/** The corpus an import goes into, as both import forms choose it (CorpusTargetFields); first `corpusId`, else the corpus worked in. */
export function useCorpusTarget(
  form: ImportFormKind,
  projectId: string,
  corpusId: string | null,
  template: SegmentationTemplateName,
) {
  const { corpora, selectedCorpus, selectCorpus, reloadCorpora } = useCorpusSelection();
  const existingCorpora = corpora?.status === "loaded" ? corpora.value : [];
  const [draft, setDraft] = useEntryState(`import.${form}.corpusTarget`, () =>
    corpusTargetDraft(corpusId ?? selectedCorpus?.corpusId ?? null, template),
  );
  const [segmentationInvalid, setSegmentationInvalid] = useState(false);
  const existingCorpusId = existingCorpora.some((candidate) => candidate.corpusId === draft.corpusId)
    ? draft.corpusId
    : null;
  return {
    draft,
    setDraft,
    reloadCorpora,
    fields: { draft, onChange: setDraft, corpora: existingCorpora, segmentationInvalid },
    /** The chosen existing corpus; `null` for a new one. */
    existingCorpusId,
    /** A new corpus still needs its name: a reason the import can't start yet. */
    nameMissing: existingCorpusId === null && draft.newName.trim() === "",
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
 * version (content.md D-18), its own and those of the libraries it pins, the ones it runs
 * first. A project without content has none, which the form says beside its button, and it
 * looks again while the project can still gain them (#215). The chosen one is the first DMW
 * ships (`shipsImport`) unless the person picks another; else the first.
 */
export function useImportWorkflow(form: ImportFormKind, projectId: string, kind: ImportFileKind = "documents") {
  const load = useCallback(
    async (signal: AbortSignal): Promise<ImportWorkflows> => {
      const importCandidates = async () => {
        const readers = (await listWorkflows(projectId, null, signal)).workflows.filter(
          (workflow) => workflow.readsSourceVersion && workflow.startsNewWork && !workflow.abstract,
        );
        // The ones the project runs first, such as a new project's "Ingest text documents"; then other library Workflows.
        return [
          ...readers.filter((workflow) => workflow.runsInProject),
          ...readers.filter((workflow) => !workflow.runsInProject),
        ];
      };
      try {
        const candidates = await importCandidates();
        if (candidates.length > 0) return { empty: null, candidates };
        // Content without items, opened for a free Thread, starts like none.
        if ((await listProjectItems(projectId, null, signal)).items.length === 0)
          return { empty: emptyProjectBlocker(await readDmwLibraryState(signal)), candidates };
        // Items now: the project may have gained its content between the two reads.
        return { empty: null, candidates: await importCandidates() };
      } catch (caught) {
        if (hasNoContentYet(toUiError(caught)))
          return { empty: emptyProjectBlocker(await readDmwLibraryState(signal)), candidates: [] };
        throw caught;
      }
    },
    [projectId],
  );
  const loaded = useLoad(load);
  useRefreshWhileVisible(loaded.refresh, loaded.state.status === "loaded" ? recheckAfter(loaded.state.value) : null);
  const [choice, setChoice] = useEntryState(`import.${form}.workflow`, "");
  const all = loaded.state.status === "loaded" ? loaded.state.value.candidates : [];
  // Only the Workflows that take what was picked: each takes one kind of file (D1 (a)).
  const candidates = all.filter((candidate) => importKindOf(candidate) === kind);
  const workflow =
    candidates.find((candidate) => candidate.reference === choice) ??
    candidates.find(shipsImport) ??
    candidates[0] ??
    null;
  /** The kind of file the listed Workflow `reference` takes; `null` if it is not listed. */
  const kindOf = (reference: string): ImportFileKind | null => {
    const listed = all.find((candidate) => candidate.reference === reference);
    return listed === undefined ? null : importKindOf(listed);
  };
  return { loaded, candidates, workflow, choose: setChoice, kindOf };
}

/**
 * What a local import uploads (content.md D-18): documents, or one document records file with at most the corpus's new
 * segmentation beside it. A corpus's uploads all run one import Workflow, which takes one kind; the server refuses the
 * other with `import_kind_mismatch` (module B, `import_kinds.py`).
 */
export type { ImportFileKind };

/** "Update the corpus from document records" takes records; every other import Workflow takes documents. */
export function importKindOf(workflow: WorkflowSummary): ImportFileKind {
  return workflow.purpose === "import_document_records" ? "document_records" : "documents";
}

interface ImportWorkflows {
  /**
   * Why the project, holding no items yet, has no import Workflow; `null` once it holds items.
   * An empty project may still gain the installation's libraries, as a new project does
   * (module B refuses content with items).
   */
  readonly empty: EmptyProjectBlocker | null;
  readonly candidates: readonly WorkflowSummary[];
}

/** Why a project without items has no import Workflow yet: the DMW library is still being installed, its installation failed, or the project has no bindings yet. */
export type EmptyProjectBlocker = "libraryInstalling" | "libraryFailed" | "noContentYet";

export function emptyProjectBlocker(library: DmwLibraryState): EmptyProjectBlocker {
  switch (library) {
    case "loading":
      return "libraryInstalling";
    case "failed":
      return "libraryFailed";
    case "installed":
      return "noContentYet";
  }
}

const RECHECK_MILLISECONDS = 5000;

/**
 * When the form looks again; `null` where nothing changes until the server's next start. The
 * server gives a new project the DMW library once it is installed, and a seed gives a project
 * its bindings, both while the form is open.
 */
export function recheckAfter(workflows: ImportWorkflows): number | null {
  return workflows.empty === null || workflows.empty === "libraryFailed" ? null : RECHECK_MILLISECONDS;
}

export type ImportWorkflowChoice = ReturnType<typeof useImportWorkflow>;

/**
 * An import Workflow DMW ships: from the DMW library the server installs, whether or not the
 * project's bindings name it. A corpus's first upload with it needs only Propose; with any other
 * it binds a custom import, which needs Manage people (module B, `POST /corpora/{id}/source-imports`;
 * Johannes, 14 Dec, "Frictionless by default").
 */
export function shipsImport(workflow: WorkflowSummary): boolean {
  return workflow.fromBasis;
}

/**
 * The import Workflow uploads into an existing corpus run: the one its first upload pinned
 * (module B, `GET /corpora/{id}/source-imports`), which a later choice does not change.
 * `null` for a new corpus or one without uploads, where the choice decides.
 */
export function useUploadWorkflow(corpusId: string | null) {
  const load = useCallback(
    (signal: AbortSignal) => (corpusId === null ? Promise.resolve(null) : readUploadWorkflow(corpusId, signal)),
    [corpusId],
  );
  return useLoad(load);
}

/** Why the import can't run with this Workflow choice yet; `null` once one is chosen or pinned. */
export function workflowBlocker(
  choice: ImportWorkflowChoice,
  pinned: LoadState<string | null> | null = null,
): "workflowsLoading" | "workflowsFailed" | EmptyProjectBlocker | "noImportWorkflow" | null {
  if (pinned !== null && pinned.status !== "loaded")
    return pinned.status === "failed" ? "workflowsFailed" : "workflowsLoading";
  if (pinned?.status === "loaded" && pinned.value !== null) return null;
  switch (choice.loaded.state.status) {
    case "loaded":
      if (choice.workflow !== null) return null;
      return choice.loaded.state.value.empty ?? "noImportWorkflow";
    case "failed":
      return "workflowsFailed";
    case "loading":
      return "workflowsLoading";
  }
}

/**
 * The tools an import Workflow's steps run, its sub-workflows' included, each once, from the
 * catalogue the Workflow view reads (`loadProcess`).
 */
export function importToolsOf(workflow: WorkflowDefinition, catalogue: ProcessCatalogue): readonly ToolSummary[] {
  const tools = new Map<string, ToolSummary>();
  const visit = (definition: WorkflowDefinition, bound: BoundDefinitions | null, seen: ReadonlySet<string>) => {
    // Bound abstract steps run their bound definitions (ADR-0043 D5); an unbound one runs no tool.
    for (const use of placementsAt(definition, bound, catalogue)) {
      if (use.kind === "workflow") {
        const sub = catalogue.workflows.get(use.workflow);
        if (sub !== undefined && !seen.has(use.workflow)) visit(sub, use.definitions, new Set([...seen, use.workflow]));
        continue;
      }
      const tool = use.kind === "step" ? catalogue.steps.get(use.step)?.tool : undefined;
      const summary = tool === null || tool === undefined ? undefined : catalogue.tools.get(tool);
      if (summary !== undefined) tools.set(summary.reference, summary);
    }
  };
  visit(workflow, null, new Set([workflow.reference]));
  return [...tools.values()];
}
