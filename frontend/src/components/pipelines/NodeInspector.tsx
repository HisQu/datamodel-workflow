import React, { useState } from "react";
import { bindPort, compatibleProducers, replaceStep, type GraphNode, type Recipe, type RecipeGraph } from "../../pipeline/graph";
import type { Reference, Schema } from "../../pipeline/types";
import AppButton from "../ui/AppButton";
import TtlMonacoEditor from "../ontology/TtlMonacoEditor";
import { FORM_CONTROL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";
import JsonField from "./JsonField";
import PromptTemplates from "./PromptTemplates";

export function ReferenceLink({ reference, onOpenThread, onOpenDocument, onOpenResult }: {
  reference: Reference; onOpenThread: (id: string) => void; onOpenDocument?: (document: Schema["DocumentRef"]) => void;
  onOpenResult?: (reference: Schema["ArtifactRef"]) => void;
}) {
  return <div className="pipeline-reference">
    {"document_id" in reference ? <>
      {onOpenDocument ? <AppButton size="xs" onClick={() => onOpenDocument(reference)}>{reference.document_id}</AppButton> : <strong>{reference.document_id}</strong>}
      <span>{reference.revision}</span>
    </> : <><strong>{reference.kind}</strong>{onOpenResult && <AppButton size="xs" onClick={() => onOpenResult(reference)}>Open exact result</AppButton>}
      {reference.origin && <AppButton size="xs" onClick={() => onOpenThread(reference.origin!.thread_id)}>Open producer thread</AppButton>}</>}
    <code>{"text_sha256" in reference ? reference.text_sha256 : reference.sha256}</code>
  </div>;
}

export default function NodeInspector({ node, stepId, spec, graph, recipe, runNode, result, readOnly, onChange,
  onValidityChange, onOpenThread, onOpenDocument, onOpenResult }: {
  node?: GraphNode | Schema["RunNode"] | Schema["RunInputNode"]; stepId?: string; spec?: Schema["StepView"];
  graph?: RecipeGraph; recipe?: Recipe; runNode?: Schema["RunNode"]; result?: Schema["StepResult"]; readOnly: boolean;
  onChange: (recipe: Recipe) => void; onValidityChange: (field: string, valid: boolean) => void;
  onOpenThread: (id: string) => void; onOpenDocument?: (document: Schema["DocumentRef"]) => void;
  onOpenResult?: (reference: Schema["ArtifactRef"]) => void;
}) {
  const [newPort, setNewPort] = useState("");
  const selectedId = node?.id ?? stepId;
  const step = recipe?.steps.find(value => value.id === selectedId);
  if (!recipe || (!node && !step)) return <aside className="pipeline-inspector app-card p-4"><p className="app-help-text">Select an input or step.</p></aside>;
  const functionNode = graph?.nodes.find(value => value.id === selectedId && value.node_type === "function");
  const basePorts = functionNode?.node_type === "function" ? functionNode.inputs : spec?.inputs;
  const additional = functionNode?.node_type === "function" ? functionNode.additional_inputs : spec?.additional_inputs;
  const ports = { ...basePorts, ...Object.fromEntries(Object.keys(step?.inputs ?? {}).filter(port => !basePorts?.[port])
    .flatMap(port => additional ? [[port, additional]] : [])) };
  const update = (patch: Partial<Schema["RecipeStep"]>) => step && onChange(replaceStep(recipe, { ...step, ...patch }));
  const link = (reference: Reference) => <ReferenceLink reference={reference} onOpenThread={onOpenThread} onOpenDocument={onOpenDocument} onOpenResult={onOpenResult} />;
  return <aside className="pipeline-inspector app-card p-4" aria-label="Node inspector">
    <h3 className="app-title">{selectedId}</h3>
    {runNode && <><p>{runNode.status.replaceAll("_", " ")}{runNode.actor_id ? ` · ${runNode.actor_id}` : ""}</p>
      {runNode.awaiting_actor_id && <p>Awaiting {runNode.awaiting_actor_id}</p>}
      {runNode.reason && <p>{runNode.reason}</p>}{runNode.output && link(runNode.output)}
      {runNode.report && <details><summary>Checks</summary><pre>{JSON.stringify(runNode.report, null, 2)}</pre></details>}
    </>}
    {node && "config" in node && <>
      <p className="app-help-text">{node.config.kind.replaceAll("_", " ")}</p>
      {node.config.kind === "saved_result" && <><p>{node.config.alias}: {node.config.declared_type}</p>{node.config.reference && link(node.config.reference)}</>}
      {node.config.kind === "material" && link(node.config.document)}
      {node.config.kind === "sources" && node.config.documents?.map(document => <ReferenceLink key={`${document.document_id}:${document.revision}`}
        reference={document} onOpenThread={onOpenThread} onOpenDocument={onOpenDocument} />)}
      <details><summary>{readOnly ? "Frozen input" : "Input selection"}</summary><pre>{JSON.stringify(node.config, null, 2)}</pre></details>
    </>}
    {step && <>
      <p className="app-help-text">{step.kind}</p>
      {!readOnly && graph && Object.entries(ports).map(([port, definition]) => <label className="pipeline-field" key={port}>
        {port} ({definition.types.join(" / ")}){definition.required ? " *" : ""}
        <select className={FORM_SELECT_CLASS} value={step.inputs?.[port] ?? ""} aria-label={`Bind ${port}`}
          onChange={event => onChange(bindPort(recipe, step.id, port, event.target.value))}>
          <option value="">Unbound</option>{compatibleProducers(graph, { id: step.id, ordinal: recipe.steps.indexOf(step) }, definition)
            .map(producer => <option key={producer.id} value={producer.id}>{producer.id}: {producer.output}</option>)}
        </select></label>)}
      {readOnly && <pre>{JSON.stringify(step.inputs, null, 2)}</pre>}
      {!readOnly && additional && <div className="pipeline-toolbar">
        <input className={FORM_CONTROL_CLASS} aria-label="Additional input name" value={newPort} onChange={event => setNewPort(event.target.value)} />
        <AppButton size="xs" disabled={!/^[a-z][a-z0-9_]*$/.test(newPort) || !!ports[newPort]}
          onClick={() => { update({ inputs: { ...step.inputs, [newPort]: "" } }); setNewPort(""); }}>Add input</AppButton>
      </div>}
      <PromptTemplates title="Initial prompts" messages={step.messages ?? []} readOnly={readOnly} onChange={messages => update({ messages })} />
      <PromptTemplates title="Feedback prompts" messages={step.feedback ?? []} readOnly={readOnly} onChange={feedback => update({ feedback })} />
      <PromptTemplates title="Finish prompts" messages={step.finish ?? []} readOnly={readOnly} onChange={finish => update({ finish })} />
      <label className="pipeline-field">Tools<input className={FORM_CONTROL_CLASS} value={(step.tools ?? []).join(", ")} readOnly={readOnly}
        onChange={event => update({ tools: event.target.value.split(",").map(value => value.trim()).filter(Boolean) })} /></label>
      <JsonField key={`${step.id}:examples`} label="Example selections" value={step.example_slots ?? {}} readOnly={readOnly}
        onChange={example_slots => update({ example_slots })} onValidityChange={onValidityChange} />
      <JsonField key={`${step.id}:ontology`} label="Ontology selections" value={step.ontology_parts ?? {}} readOnly={readOnly}
        onChange={ontology_parts => update({ ontology_parts })} onValidityChange={onValidityChange} />
      {!readOnly && <AppButton size="xs" variant="danger" disabled={recipe.steps.length < 2}
        onClick={() => onChange({ ...recipe, steps: recipe.steps.filter(value => value.id !== step.id) })}>Remove step</AppButton>}
    </>}
    {result && ["tbox", "abox", "shapes"].map(field => typeof result.payload[field] === "string" && <details key={field}>
      <summary>{field}</summary><TtlMonacoEditor rawTtl={result.payload[field] as string} height={240} /></details>)}
  </aside>;
}
