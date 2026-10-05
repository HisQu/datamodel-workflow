import { internalLinkProps } from "../ui/internalLink";
import type { InternalLinkEvent } from "../ui/internalLink";
import { useState } from 'react';
import AppButton from '../ui/AppButton';
import { bindPort, compatibleProducers, replaceStep, type GraphNode, type OpenReference, type Recipe, type RecipeGraph, type Schema } from './graph';

export function JsonField<T>({ label, value, disabled, onChange }: { label: string; value: T; disabled?: boolean; onChange: (value: T) => void }) {
  const [error, setError] = useState('');
  return <label>{label}<textarea className="app-input" key={JSON.stringify(value)}
    defaultValue={JSON.stringify(value, null, 2)} disabled={disabled} onBlur={event => {
      try { onChange(JSON.parse(event.target.value)); setError(''); }
      catch { setError('Enter valid JSON.'); }
    }} />{error && <span role="alert" className="pipeline-error">{error}</span>}</label>;
}

function Messages({ title, messages, readOnly, onChange }: {
  title: string; messages: Schema['PromptMessage'][]; readOnly: boolean; onChange: (messages: Schema['PromptMessage'][]) => void;
}) {
  return <section><h4>{title}</h4>{messages.map((message, ordinal) => <div className="pipeline-message" key={ordinal}>
    <select aria-label={`${title} role ${ordinal + 1}`} className="app-input" value={message.role} disabled={readOnly}
      onChange={event => onChange(messages.map((item, index) => index === ordinal ? { ...item, role: event.target.value as Schema['PromptMessage']['role'] } : item))}>
      <option value="system">System</option><option value="developer">Developer</option><option value="user">User</option>
    </select>
    <textarea className="app-input" aria-label={`${title} template ${ordinal + 1}`} value={message.template} readOnly={readOnly}
      onChange={event => onChange(messages.map((item, index) => index === ordinal ? { ...item, template: event.target.value } : item))} />
    {!readOnly && <AppButton size="xs" onClick={() => onChange(messages.filter((_item, index) => index !== ordinal))} aria-label={`Remove ${title} message ${ordinal + 1}`}>×</AppButton>}
  </div>)}{!readOnly && <AppButton size="xs" onClick={() => onChange([...messages, { role: 'user', template: '' }])}>Add message</AppButton>}</section>;
}

function InputConfiguration({ node, recipe, readOnly, onChange, onOpenReference }: {
  node: Schema['GraphInputNode'] | Schema['RunInputNode']; recipe: Recipe; readOnly: boolean;
  onChange: (recipe: Recipe) => void; onOpenReference: (reference: OpenReference, event?: InternalLinkEvent) => void;
}) {
  const config = node.config;
  const path = node.recipe_path?.split('/').slice(1).map(part => part.replaceAll('~1', '/').replaceAll('~0', '~'));
  const step = path?.[0] === 'steps' ? recipe.steps[Number(path[1])] : undefined;
  const alias = path?.at(-1);
  const updateSlot = (rule: Schema['ExampleSlot']) => step && alias && onChange(replaceStep(recipe,
    { ...step, example_slots: { ...step.example_slots, [alias]: rule } }));
  const updatePart = (rule: Schema['OntologyPartReference']) => step && alias && onChange(replaceStep(recipe,
    { ...step, ontology_parts: { ...step.ontology_parts, [alias]: rule } }));
  return <>
    <p className="pipeline-help">{readOnly ? 'Pinned input from this exact run.' : 'Configuration is selected and frozen when the run is prepared.'}</p>
    {config.kind === 'sources' && <>
      {!readOnly && <JsonField label="Allowed project / corpus pairs" value={recipe.applicability?.corpora ?? []}
        onChange={corpora => onChange({ ...recipe, applicability: corpora.length ? { corpora } : null })} />}
      {config.documents?.map(document => <AppButton key={`${document.document_id}:${document.revision}`} size="xs"
        {...internalLinkProps(onOpenReference, document)}>{document.document_id} · {document.revision}</AppButton>)}
    </>}
    {config.kind === 'examples' && config.rule && step && alias && <>
      <label>Result type<select className="app-input" disabled={readOnly} value={step.example_slots?.[alias]?.result_type ?? config.rule.result_type}
        onChange={event => updateSlot({ ...config.rule!, result_type: event.target.value as Schema['ExampleSlot']['result_type'] })}>
        <option value="annotations">Annotations</option><option value="model">Model</option><option value="cqs">Competency questions</option>
      </select></label>
      <label>Maximum accepted examples<input className="app-input" type="number" min={0} disabled={readOnly}
        value={step.example_slots?.[alias]?.max_count ?? config.rule.max_count}
        onChange={event => updateSlot({ ...config.rule!, max_count: Number(event.target.value) })} /></label>
      <JsonField label="Example selection rule" value={step.example_slots?.[alias] ?? config.rule} disabled={readOnly} onChange={updateSlot} />
    </>}
    {config.kind === 'ontology' && config.rule && step && alias && <JsonField label="Selected modules / terms"
      value={step.ontology_parts?.[alias] ?? config.rule} disabled={readOnly} onChange={updatePart} />}
    {config.kind === 'material' && <>
      <AppButton size="xs" {...internalLinkProps(onOpenReference, config.document)}>Open exact document</AppButton>
      {!readOnly && <JsonField label={`Material ${config.alias}`} value={recipe.materials?.[config.alias] ?? config.document}
        onChange={document => onChange({ ...recipe, materials: { ...recipe.materials, [config.alias]: document } })} />}
    </>}
    {config.kind === 'saved_result' && <>
      <p>Result alias: {config.alias} · {config.declared_type}</p>
      {config.reference ? <AppButton size="xs" {...internalLinkProps(onOpenReference, config.reference!)}>Open frozen result</AppButton> : <p className="pipeline-help">Bind an exact saved result in run settings.</p>}
      {!readOnly && <label>Declared result type<input className="app-input" value={recipe.external_inputs?.[config.alias] ?? config.declared_type}
        onChange={event => onChange({ ...recipe, external_inputs: { ...recipe.external_inputs, [config.alias]: event.target.value } })} /></label>}
    </>}
    {config.kind === 'instruction' && <p className="pipeline-help">Set the run instruction below the canvas. Prepared instructions appear here after freezing.</p>}
    {readOnly && <pre>{JSON.stringify(config, null, 2)}</pre>}
  </>;
}

export default function NodeInspector({ node, stepId, spec, graph, recipe, runNode, readOnly, onChange, onOpenReference }: {
  node?: GraphNode | Schema['RunNode'] | Schema['RunInputNode']; graph?: RecipeGraph;
  stepId?: string; spec?: Schema['StepView'];
  recipe?: Recipe; runNode?: Schema['RunNode']; readOnly: boolean;
  onChange: (recipe: Recipe) => void; onOpenReference: (reference: OpenReference, event?: InternalLinkEvent) => void;
}) {
  const [newPort, setNewPort] = useState('');
  const selectedId = node?.id ?? stepId;
  const step = recipe?.steps.find(item => item.id === selectedId);
  if (!recipe || (!node && !step)) return <aside className="pipeline-inspector app-card p-4"><p>Select a node to inspect its inputs, prompts and results.</p></aside>;
  const functionNode = graph?.nodes.find(item => item.id === selectedId && item.node_type === 'function');
  const basePorts = functionNode?.node_type === 'function' ? functionNode.inputs : spec?.inputs;
  const additional = functionNode?.node_type === 'function' ? functionNode.additional_inputs : spec?.additional_inputs;
  const ports = { ...basePorts, ...Object.fromEntries(Object.keys(step?.inputs ?? {}).filter(port => !basePorts?.[port]).flatMap(port => additional ? [[port, additional]] : [])) };
  const update = (patch: Partial<Schema['RecipeStep']>) => step && onChange(replaceStep(recipe, { ...step, ...patch }));
  return <aside className="pipeline-inspector app-card p-4" aria-label="Node inspector">
    <h3>{selectedId}</h3>
    {runNode && <>
      <p>{runNode.mode === 'ai' ? 'AI' : runNode.mode === 'human' ? 'Person' : 'Computed'} · {runNode.status.replaceAll('_', ' ')}</p>
      {runNode.actor_id && <p>Recorded actor: {runNode.actor_id}</p>}
      {runNode.awaiting_actor_id && <p>Awaiting: {runNode.awaiting_actor_id}</p>}
      {runNode.calls.map((call, ordinal) => <p key={ordinal} className="pipeline-help">Recorded call: {call.provider} · requested {call.requested_model}
        {call.provider_model ? ` · reported ${call.provider_model}` : ''} · {call.connection_mode}</p>)}
      {runNode.software && <details><summary>Recorded software</summary><pre>{JSON.stringify(runNode.software, null, 2)}</pre></details>}
      {runNode.reason && <p>{runNode.reason}</p>}
      {runNode.output && <AppButton {...internalLinkProps(onOpenReference, runNode.output!)}>Open exact {runNode.output.kind} result</AppButton>}
      {runNode.report && <pre>{JSON.stringify(runNode.report, null, 2)}</pre>}
      {runNode.check_evidence && <pre>{JSON.stringify(runNode.check_evidence, null, 2)}</pre>}
    </>}
    {node && 'config' in node && <InputConfiguration node={node} recipe={recipe} readOnly={readOnly} onChange={onChange} onOpenReference={onOpenReference} />}
    {step && <>
      <p className="pipeline-help">{step.kind} · {readOnly ? 'Frozen authored recipe' : 'Authored recipe; validate changes before running'}</p>
      {!readOnly && graph && Object.entries(ports).map(([port, definition]) => <label key={port}>
        {port} · {definition.types.join(' / ')} {definition.required ? '(required)' : '(optional)'}
        <select className="app-input" value={step.inputs?.[port] ?? ''} disabled={readOnly} onChange={event => onChange(bindPort(recipe, step.id, port, event.target.value))}>
          <option value="">Unbound</option>
          {compatibleProducers(graph, { id: step.id, ordinal: recipe.steps.indexOf(step) }, definition).map(producer => <option key={producer.id} value={producer.id}>{producer.id} · {producer.output}</option>)}
        </select>
      </label>)}
      {readOnly && <pre>{JSON.stringify(step.inputs, null, 2)}</pre>}
      {!readOnly && additional && <div className="pipeline-toolbar">
        <input className="app-input" aria-label="Additional input name" placeholder="Additional input name" value={newPort} onChange={event => setNewPort(event.target.value)} />
        <AppButton size="xs" disabled={!/^[a-z][a-z0-9_]*$/.test(newPort)} onClick={() => { update({ inputs: { ...step.inputs, [newPort]: '' } }); setNewPort(''); }}>Add named input</AppButton>
      </div>}
      <Messages title="Initial prompts" messages={step.messages ?? []} readOnly={readOnly} onChange={messages => update({ messages })} />
      <Messages title="Feedback prompts" messages={step.feedback ?? []} readOnly={readOnly} onChange={feedback => update({ feedback })} />
      <Messages title="Finish prompts" messages={step.finish ?? []} readOnly={readOnly} onChange={finish => update({ finish })} />
      <label>Declared tools<input className="app-input" value={(step.tools ?? []).join(', ')} readOnly={readOnly}
        onChange={event => update({ tools: event.target.value.split(',').map(value => value.trim()).filter(Boolean) })} /></label>
      {!readOnly && <>
        <JsonField label="Named example selections" value={step.example_slots ?? {}} onChange={example_slots => update({ example_slots })} />
        <JsonField label="Named ontology selections" value={step.ontology_parts ?? {}} onChange={ontology_parts => update({ ontology_parts })} />
        <AppButton variant="danger" onClick={() => onChange({ ...recipe, steps: recipe.steps.filter(item => item.id !== step.id) })}>Remove function</AppButton>
      </>}
    </>}
  </aside>;
}
