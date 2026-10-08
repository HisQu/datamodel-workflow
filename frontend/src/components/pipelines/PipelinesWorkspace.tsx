import React, { useCallback, useEffect, useState } from "react";
import type { Connection } from "@xyflow/react";
import { useAuth } from "../../auth/AuthContext";
import useBackendClient from "../../api/useBackendClient";
import { useOntologyBranch } from "../../ontologyBranch/OntologyBranchContext";
import useRecipeDesign from "../../pipeline/useRecipeDesign";
import usePipelineRun from "../../pipeline/usePipelineRun";
import { bindPort, compatibleProducers, movedLayout, type GraphNode, type Schema } from "../../pipeline/graph";
import { sourceKey } from "../../pipeline/types";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";
import PipelineCanvas from "./PipelineCanvas";
import NodeInspector from "./NodeInspector";
import SharedRecipeFields from "./SharedRecipeFields";
import PipelineRunSettings from "./PipelineRunSettings";
import PipelineBatch from "./PipelineBatch";
import "./pipelines.css";

export interface Props {
  onOpenThread: (threadId: string) => void;
  threadId?: string;
  documentIds?: string[];
  onOpenDocument?: (document: Schema["DocumentRef"]) => void;
  resultSeed?: Schema["ArtifactRef"];
  onOpenResult?: (reference: Schema["ArtifactRef"]) => void;
  modelAuthority?: Schema["ArtifactRef"];
  release?: Schema["ExtractionReleaseView"];
}

export default function PipelinesWorkspace(props: Props) {
  const { userId, accountLoadFailed } = useAuth();
  const { activeBranch } = useOntologyBranch();
  if (!userId) return <section className="pipelines-page" aria-label="Pipelines"><p role={accountLoadFailed ? "alert" : "status"}>
    {accountLoadFailed ? "Account unavailable" : "Loading account…"}</p></section>;
  return <OwnerPipelinesWorkspace key={JSON.stringify([userId, activeBranch, props.threadId, props.resultSeed])} ownerId={userId} branch={activeBranch} {...props} />;
}

function OwnerPipelinesWorkspace({ ownerId, branch, threadId, documentIds, onOpenThread, onOpenDocument, resultSeed, onOpenResult, modelAuthority, release }: Props & { ownerId: string; branch: string }) {
  const api = useBackendClient();
  const design = useRecipeDesign(api, ownerId, branch, resultSeed);
  const needsModel = design.graph?.nodes.some(value => value.node_type === "function" && value.mode === "ai") ?? false;
  const run = usePipelineRun(api, ownerId, branch, design.savedRecipe, threadId, documentIds, resultSeed, modelAuthority, release, needsModel);
  const [mode, setMode] = useState<"design" | "run">(threadId && !resultSeed ? "run" : "design");
  const [selectedNode, setSelectedNode] = useState<string>();
  const [invalidFields, setInvalidFields] = useState<Record<string, boolean>>({});
  const validity = useCallback((field: string, valid: boolean) => setInvalidFields(current => ({ ...current, [field]: !valid })), []);
  const invalid = Object.values(invalidFields).some(Boolean);
  const readOnly = mode === "run";
  const recipe = readOnly ? run.recording.data?.prepared.recipe : design.recipe;
  const graph = readOnly ? run.nodes.data : design.graph;
  const definitions: Array<GraphNode | Schema["RunNode"] | Schema["RunInputNode"]> = graph ? "recipe" in graph ? graph.nodes : [...graph.inputs, ...graph.nodes] : [];
  const selected = definitions.find(node => node.id === selectedNode);
  const runNode = readOnly ? run.nodes.data?.nodes.find(node => node.id === selectedNode) : undefined;
  const checkpoint = readOnly ? run.recording.data?.checkpoints.find(value => value.step_id === selectedNode) : undefined;
  const failures = [design.starters.error, readOnly ? run.thread.error : design.graphQuery.error,
    readOnly ? run.nodes.error : design.layoutQuery.error, readOnly ? run.recording.error : design.steps.error, run.models.error, design.error].filter(Boolean);
  const recipeIdentity = design.selected ? sourceKey(design.selected.source, design.selected.id) : "";
  useEffect(() => { setSelectedNode(undefined); setInvalidFields({}); }, [recipeIdentity]);
  useEffect(() => { if (run.started) setMode("run"); }, [run.started]);
  function openDesign() {
    if (!readOnly) return;
    const frozen = run.recording.data?.prepared.recipe;
    if (frozen) design.choose(frozen.source, frozen.id);
    setMode("design"); setSelectedNode(undefined);
  }
  function connect(value: Connection) {
    const target = design.graph?.nodes.find(node => node.id === value.target && node.node_type === "function");
    if (!design.recipe || !design.graph || target?.node_type !== "function" || !value.targetHandle) return;
    const port = target.inputs[value.targetHandle];
    if (port && compatibleProducers(design.graph, target, port).some(node => node.id === value.source)) {
      design.change(bindPort(design.recipe, target.id, value.targetHandle, value.source));
    }
  }
  return <section className="pipelines-page" aria-label="Pipelines">
    <header className="pipeline-toolbar"><h1 className="app-title">Pipelines</h1>
      <AppButton variant={readOnly ? "secondary" : "primary"} disabled={readOnly && !!run.thread.data?.prepared && !run.recording.data} onClick={openDesign}>Design</AppButton>
      <AppButton variant={readOnly ? "primary" : "secondary"} disabled={!run.threadId} onClick={() => { setMode("run"); setSelectedNode(undefined); }}>Run</AppButton>
      {run.threadId && <AppButton onClick={() => onOpenThread(run.threadId!)}>Open thread</AppButton>}
    </header>
    {!readOnly && <div className="pipeline-toolbar">
      <select className={FORM_SELECT_CLASS} aria-label="Configured starter" value={recipeIdentity}
        onChange={event => { const starter = design.availableStarters.find(value => sourceKey(value.source, value.recipe_id) === event.target.value);
          if (starter) design.choose(starter.source, starter.recipe_id); }}>
        <option value="">Select pipeline</option>
        {design.selected && !design.starters.data?.items.some(value => sourceKey(value.source, value.recipe_id) === recipeIdentity) &&
          <option value={recipeIdentity}>{design.selected.id}</option>}
        {design.availableStarters.map(value => <option key={sourceKey(value.source, value.recipe_id)} value={sourceKey(value.source, value.recipe_id)}>{value.display_name}</option>)}
      </select>
      <AppButton disabled={!design.recipe || design.busy || invalid} onClick={design.validate}>Validate</AppButton>
      {!design.canUpdate && <input className={FORM_CONTROL_CLASS} aria-label="Personal recipe ID" placeholder="Personal recipe ID" value={design.copyId}
        onChange={event => design.setCopyId(event.target.value)} />}
      <AppButton disabled={!design.recipe || design.busy || invalid || design.dirty || !/^[a-z][a-z0-9_-]*$/.test(design.targetId)} onClick={design.save}>
        {design.canUpdate ? "Save recipe" : "Save personal copy"}</AppButton>
      <AppButton disabled={!design.layoutDraft || design.busy || design.dirty || design.unsaved || invalid || !design.layoutQuery.data} onClick={design.saveLayout}>Save layout</AppButton>
    </div>}
    {readOnly && <div className="pipeline-toolbar"><label className="pipeline-field">Attempt<select className={FORM_SELECT_CLASS} value={run.runId} onChange={event => { run.setRunId(event.target.value); setSelectedNode(undefined); }}>
      <option value="">Latest run</option>{run.thread.data?.items.flatMap(item => item.body.type === "prepared" ? [<option key={item.body.run_id} value={item.body.run_id}>{item.body.run_id}</option>] : [])}
    </select></label><AppButton onClick={() => void run.refresh()}>Refresh</AppButton>
      <p className="app-help-text">{run.nodes.data?.status ?? run.thread.data?.status}{run.nodes.data?.reason ? `: ${run.nodes.data.reason}` : ""}</p>
    </div>}
    {failures.map((error, index) => <p key={index} className="app-error-text" role="alert">{error instanceof Error ? error.message : "Pipeline unavailable"}</p>)}
    {design.dirty && !readOnly && <p className="app-help-text">Validate changes to update the graph.</p>}
    {design.unsaved && !readOnly && <p className="app-help-text">Save the validated recipe before preparing a run.</p>}
    {!readOnly && design.recipe && <div className="pipeline-toolbar" aria-label="Step palette">
      {design.steps.data?.map(spec => <AppButton key={spec.kind} size="xs" disabled={design.busy} onClick={() => {
        const value = design.recipe!; const existingIds = new Set(value.steps.map(step => step.id));
        let number = 1; while (existingIds.has(`${spec.kind}_${number}`)) number += 1;
        const id = `${spec.kind}_${number}`;
        design.change({ ...value, steps: [...value.steps, { id, kind: spec.kind, inputs: {}, messages: spec.mode === "ai" ? [{ role: "user", template: "" }] : [] }] });
        setSelectedNode(id);
      }}>Add {spec.kind}</AppButton>)}
    </div>}
    <div className="pipeline-workspace">
      {graph ? <PipelineCanvas graph={graph} layout={readOnly ? { positions: {} } : design.layout} selectedId={selectedNode} readOnly={readOnly} onSelect={setSelectedNode}
        onMove={(id, position) => design.setLayoutDraft(current => movedLayout(current ?? design.layout, id, position))}
        onViewport={viewport => design.setLayoutDraft(current => ({ ...(current ?? design.layout), viewport }))} onConnect={connect} />
        : <div className="app-card p-4"><p role="status">{readOnly ? hasRecording(run) ? "Loading run…" : "No frozen run" : design.starters.isPending || design.graphQuery.isFetching ? "Loading pipeline…" : "Select a configured pipeline"}</p></div>}
      <NodeInspector key={`${mode}:${selectedNode}`} node={selected} stepId={selectedNode} recipe={recipe} graph={readOnly ? undefined : design.graph}
        spec={design.steps.data?.find(spec => spec.kind === recipe?.steps.find(step => step.id === selectedNode)?.kind)} runNode={runNode} result={checkpoint?.result ?? undefined}
        readOnly={readOnly} onChange={design.change} onValidityChange={validity} onOpenThread={onOpenThread} onOpenDocument={onOpenDocument} onOpenResult={onOpenResult} />
    </div>
    {recipe && <details className="app-card p-4"><summary>Recipe revision</summary><p>{recipe.id}</p><p>{recipe.source.repository} / {recipe.source.path}</p><code>{recipe.source.commit_sha}</code></details>}
    {!readOnly && design.recipe && <>
      <SharedRecipeFields key={recipeIdentity} recipe={design.recipe} onChange={design.change} onValidityChange={validity} />
      <PipelineRunSettings run={run} canPrepare={!!design.savedRecipe && !invalid && !design.busy} onOpenThread={onOpenThread} onOpenDocument={onOpenDocument} onOpenResult={onOpenResult} />
      <PipelineBatch run={run} ownerId={ownerId} branch={branch} canPrepare={!!design.savedRecipe && !invalid && !design.busy} onOpenThread={onOpenThread} />
    </>}
  </section>;
}

function hasRecording(run: ReturnType<typeof usePipelineRun>) { return !!run.runId || !!run.thread.data?.prepared; }
