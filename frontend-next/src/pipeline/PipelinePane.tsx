import { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { type Connection } from '@xyflow/react';
import { api, requireData } from '../api/client';
import AppButton from '../ui/AppButton';
import PipelineCanvas from './PipelineCanvas';
import NodeInspector, { JsonField } from './NodeInspector';
import { bindPort, compatibleProducers, movedLayout, recipeContent, type OpenReference, type Recipe, type RecipeGraph, type Schema } from './graph';
import './pipeline.css';

export interface PipelinePaneProps {
  threadId?: string;
  recipeId?: string;
  branch: string;
  onOpenReference: (reference: OpenReference) => void;
}

type RunCommand = Pick<Schema['RunRecipe'], 'thread_id' | 'expected_revision' | 'recipe_id' | 'recipe' | 'recipe_source' | 'intent' | 'document_ids' | 'input_references' | 'selection'>;

function selectionFor(model: Schema['ModelCapability']): Schema['CompletionSelection'] {
  const provider = model.provider;
  if (provider !== 'openai' && provider !== 'google' && provider !== 'anthropic' && provider !== 'kisski' && provider !== 'test') {
    throw new Error(`Provider ${provider} cannot execute this recipe.`);
  }
  return { provider, model: model.provider_model_id, connection_id: model.connection_id, connection_mode: model.connection_mode ?? 'api' };
}

export default function PipelinePane({ threadId, recipeId, branch, onOpenReference }: PipelinePaneProps) {
  const queries = useQueryClient();
  const [mode, setMode] = useState<'design' | 'run'>(threadId ? 'run' : 'design');
  const [chosenRecipe, setChosenRecipe] = useState(recipeId ?? '');
  const [personalCommit, setPersonalCommit] = useState<string>();
  const [savedRepository, setSavedRepository] = useState<string>();
  const [savedBlob, setSavedBlob] = useState<string>();
  const [draft, setDraft] = useState<Recipe>();
  const [validated, setValidated] = useState<RecipeGraph>();
  const [selectedNode, setSelectedNode] = useState<string>();
  const [runId, setRunId] = useState('');
  const [layoutDraft, setLayoutDraft] = useState<Schema['RecipeLayout']>();
  const [copyId, setCopyId] = useState('');
  const [modelKey, setModelKey] = useState('');
  const [instruction, setInstruction] = useState<string>();
  const [documentIds, setDocumentIds] = useState<string>();
  const [inputReferences, setInputReferences] = useState<NonNullable<Schema['RunRecipe']['input_references']>>({});
  const [preview, setPreview] = useState<{ prepared: Schema['PreparedRun']; command: RunCommand }>();
  const [message, setMessage] = useState('');
  useEffect(() => {
    setChosenRecipe(recipeId ?? ''); setMode(threadId ? 'run' : 'design'); setRunId('');
    setPersonalCommit(undefined); setSavedRepository(undefined); setSavedBlob(undefined);
    setDraft(undefined); setValidated(undefined); setSelectedNode(undefined); setLayoutDraft(undefined);
    setPreview(undefined); setInstruction(undefined); setDocumentIds(undefined); setInputReferences({}); setMessage('');
  }, [recipeId, threadId, branch]);

  const starters = useQuery({ queryKey: ['pipeline-starters', branch], enabled: mode === 'design', queryFn: async () =>
    requireData(await api.GET('/api/pipelines/starters')) });
  const thread = useQuery({ queryKey: ['pipeline-thread', threadId, branch], enabled: !!threadId,
    queryFn: async () => requireData(await api.GET('/api/runs/{thread_id}', { params: { path: { thread_id: threadId! } } })),
    refetchInterval: mode === 'run' ? 5000 : false });
  const id = chosenRecipe || recipeId || thread.data?.recipe_id || starters.data?.items[0]?.id || '';
  const graphQuery = useQuery({ queryKey: ['pipeline-graph', id, personalCommit, savedRepository, branch], enabled: !!id && mode === 'design',
    queryFn: async () => requireData(await api.GET('/api/recipes/{recipe_id}/graph',
      { params: { path: { recipe_id: id }, query: { personal_commit: personalCommit, repository: savedRepository } } })) });
  const layoutQuery = useQuery({ queryKey: ['pipeline-layout', id, personalCommit, savedRepository, branch], enabled: !!id && mode === 'design',
    queryFn: async () => requireData(await api.GET('/api/recipes/{recipe_id}/layout',
      { params: { path: { recipe_id: id }, query: { personal_commit: personalCommit, repository: savedRepository } } })) });
  const nodes = useQuery({ queryKey: ['pipeline-run-nodes', threadId, runId, branch], enabled: !!threadId && (!!runId || !!thread.data?.prepared),
    queryFn: async () => requireData(await api.GET('/api/runs/{thread_id}/nodes',
      { params: { path: { thread_id: threadId! }, query: { run_id: runId || undefined } } })),
    refetchInterval: mode === 'run' && !runId ? 3000 : false });
  const recording = useQuery({ queryKey: ['pipeline-recording', threadId, nodes.data?.run_id], enabled: !!threadId && !!nodes.data,
    queryFn: async () => requireData(await api.GET('/api/runs/{thread_id}/recording',
      { params: { path: { thread_id: threadId! }, query: { run_id: nodes.data!.run_id } } })) });
  const steps = useQuery({ queryKey: ['pipeline-step-catalogue'], enabled: mode === 'design', queryFn: async () => requireData(await api.GET('/api/steps')) });
  const models = useQuery({ queryKey: ['pipeline-model-catalogue'], enabled: mode === 'design' && !!threadId,
    queryFn: async () => requireData(await api.GET('/api/models/catalog', { params: { query: { use_case: 'general' } } })) });

  const graph = validated ?? graphQuery.data;
  const recipe = draft ?? graph?.recipe;
  const dirty = !!recipe && !!graph && recipeContent(recipe) !== recipeContent(graph.recipe);
  const layout = layoutDraft ?? layoutQuery.data?.layout ?? { positions: {} };
  const readOnly = mode === 'run';
  const displayedRecipe = readOnly ? recording.data?.prepared.recipe : recipe;
  const displayedGraph = readOnly ? nodes.data : graph;
  const selected = displayedGraph && ('recipe' in displayedGraph ? displayedGraph.nodes : [...displayedGraph.inputs, ...displayedGraph.nodes])
    .find(node => node.id === selectedNode);
  const progress = readOnly ? nodes.data?.nodes.find(node => node.id === selectedNode) : undefined;
  const failures = [readOnly ? null : starters.error, mode === 'design' ? graphQuery.error : nodes.error, thread.error,
    readOnly ? recording.error : layoutQuery.error, readOnly ? null : steps.error, readOnly ? null : models.error].filter(Boolean);

  function changeRecipe(value: Recipe) { setDraft(value); setPreview(undefined); setMessage(''); }
  function choose(value: string, repository?: string) {
    setChosenRecipe(value); setPersonalCommit(undefined); setSavedRepository(repository); setSavedBlob(undefined); setDraft(undefined); setValidated(undefined);
    setSelectedNode(undefined); setLayoutDraft(undefined); setPreview(undefined); setCopyId(''); setMessage('');
  }
  const validate = useMutation({ mutationFn: async () => {
    if (!recipe) throw new Error('Select a recipe.');
    return requireData(await api.POST('/api/recipes/{recipe_id}/validate', {
      params: { path: { recipe_id: id } }, body: { content: recipeContent(recipe), personal_commit: personalCommit, repository: savedRepository },
    }));
  }, onSuccess: result => { setValidated(result); setDraft(result.recipe); setPreview(undefined); setMessage('Recipe is valid. No model calls were made.'); } });
  const save = useMutation({ mutationFn: async () => {
    if (!recipe || dirty) throw new Error('Validate the authored changes before saving.');
    const target = personalCommit ? id : copyId.trim();
    if (!/^[a-z][a-z0-9_-]*$/.test(target)) throw new Error('Choose a personal recipe ID using lowercase letters, digits, underscores or hyphens.');
    return requireData(await api.PUT('/api/pipelines/personal/{set_id}', {
      params: { path: { set_id: target }, query: { repository: recipe.source.repository } },
      body: { content: recipeContent({ ...recipe, id: target }), expected_blob_sha: personalCommit ? savedBlob : null },
    }));
  }, onSuccess: result => {
    setChosenRecipe(result.set_id); setPersonalCommit(result.source.commit_sha); setSavedRepository(result.source.repository); setSavedBlob(result.blob_sha);
    setDraft(undefined); setValidated(undefined); setPreview(undefined); setMessage('Personal recipe saved at an exact Git revision.');
    void queries.invalidateQueries({ queryKey: ['pipeline-starters'] });
  } });
  const saveLayout = useMutation({ mutationFn: async () => {
    if (!graphQuery.data || graph?.semantic_sha256 !== graphQuery.data.semantic_sha256 || dirty) throw new Error('Save the recipe content before persisting this layout.');
    return requireData(await api.PUT('/api/recipes/{recipe_id}/layout', {
      params: { path: { recipe_id: id }, query: { personal_commit: personalCommit, repository: savedRepository } },
      body: { layout, expected_revision: layoutQuery.data?.revision ?? 0, semantic_sha256: graphQuery.data.semantic_sha256 },
    }));
  }, onSuccess: result => {
    queries.setQueryData(['pipeline-layout', id, personalCommit, savedRepository, branch], result); setLayoutDraft(undefined); setMessage('Layout saved. Recipe content is unchanged.');
  } });
  const prepare = useMutation({ mutationFn: async () => {
    if (!threadId || !thread.data || !recipe || dirty) throw new Error('Select a thread and validate the recipe before previewing.');
    const model = models.data?.models.find(item => `${item.connection_id}:${item.provider}:${item.provider_model_id}` === modelKey);
    const command: RunCommand = {
      thread_id: threadId, expected_revision: thread.data.revision, recipe_id: id, recipe, recipe_source: recipe.source,
      intent: instruction ?? thread.data.intent ?? '',
      document_ids: documentIds === undefined ? thread.data.document_ids ?? [] : documentIds.split(',').map(value => value.trim()).filter(Boolean),
      input_references: inputReferences,
      selection: model ? selectionFor(model) : null,
    };
    return { command, prepared: requireData(await api.POST('/api/runs/preview', { body: command })) };
  }, onSuccess: result => { setPreview(result); setMessage('Inputs and execution policy frozen for review. Preview did not dispatch a model call.'); } });
  const start = useMutation({ mutationFn: async () => {
    if (!preview) throw new Error('Preview the exact run first.');
    return requireData(await api.POST('/api/runs', { body: { ...preview.command, expected_prepared_sha256: preview.prepared.input_sha256 } }));
  }, onSuccess: result => {
    queries.setQueryData(['pipeline-thread', threadId, branch], result); setPreview(undefined); setRunId(''); setMode('run');
    void queries.invalidateQueries({ queryKey: ['pipeline-run-nodes', threadId] });
    void queries.invalidateQueries({ queryKey: ['workspace-threads'] });
  } });
  const mutationError = validate.error ?? save.error ?? saveLayout.error ?? prepare.error ?? start.error;
  const busy = validate.isPending || save.isPending || prepare.isPending || start.isPending;

  function connect(connection: Connection) {
    if (!recipe || readOnly || !connection.targetHandle) return;
    const target = graph?.nodes.find(node => node.id === connection.target && node.node_type === 'function');
    if (target?.node_type !== 'function' || !target.inputs[connection.targetHandle]) { setMessage('Bind context selections in the node inspector.'); return; }
    if (!graph || !compatibleProducers(graph, target, target.inputs[connection.targetHandle]).some(node => node.id === connection.source)) {
      setMessage(`Bind a preceding saved result of type ${target.inputs[connection.targetHandle].types.join(' / ')}.`); return;
    }
    changeRecipe(bindPort(recipe, connection.target, connection.targetHandle, connection.source));
  }

  return <section className="pipeline-pane" aria-label="Pipeline workspace">
    <header className="pipeline-toolbar">
      <h2>Pipeline</h2>
      <AppButton variant={!readOnly ? 'primary' : 'secondary'} onClick={() => setMode('design')}>Design</AppButton>
      <AppButton variant={readOnly ? 'primary' : 'secondary'} disabled={!threadId} onClick={() => setMode('run')}>Run</AppButton>
      {!readOnly ? <select className="app-input" aria-label="Recipe starter" value={JSON.stringify([savedRepository ?? recipe?.source.repository ?? starters.data?.items.find(item => item.id === id)?.prompt_set.source.repository, id])} onChange={event => {
        const chosen = starters.data?.items.find(item => JSON.stringify([item.prompt_set.source.repository, item.id]) === event.target.value);
        choose(chosen?.id ?? '', chosen?.prompt_set.source.repository);
      }}>
        {!starters.data?.items.some(item => item.id === id && item.prompt_set.source.repository === recipe?.source.repository) && id && <option value={JSON.stringify([savedRepository ?? recipe?.source.repository, id])}>{id}</option>}
        <option value="">Select starter</option>{starters.data?.items.map(item => <option key={`${item.prompt_set.source.repository}:${item.id}`} value={JSON.stringify([item.prompt_set.source.repository, item.id])}>{item.display_name}</option>)}
      </select> : <select className="app-input" aria-label="Run revision" value={runId} onChange={event => { setRunId(event.target.value); setSelectedNode(undefined); }}>
        <option value="">Latest recorded run</option>
        {thread.data?.items.filter(item => item.body.type === 'prepared').map(item => item.body.type === 'prepared' &&
          <option key={item.body.run_id} value={item.body.run_id}>{item.body.run_id}</option>)}
      </select>}
      {!readOnly && <>
        <AppButton disabled={busy || !recipe} onClick={() => validate.mutate()}>Validate</AppButton>
        {!personalCommit && <input className="app-input" aria-label="Personal recipe ID" placeholder="Personal recipe ID" value={copyId} onChange={event => setCopyId(event.target.value)} />}
        <AppButton disabled={busy || dirty || !recipe || (!personalCommit && !copyId.trim())} onClick={() => save.mutate()}>{personalCommit ? 'Save recipe' : 'Save personal copy'}</AppButton>
        <AppButton disabled={!layoutDraft || saveLayout.isPending || dirty || graph?.semantic_sha256 !== graphQuery.data?.semantic_sha256} onClick={() => saveLayout.mutate()}>Save layout</AppButton>
        {saveLayout.error && <AppButton onClick={() => { setLayoutDraft(undefined); void layoutQuery.refetch(); }}>Reload layout</AppButton>}
      </>}
    </header>
    {failures.map((error, ordinal) => <p key={ordinal} className="pipeline-error" role="alert">{String(error instanceof Error ? error.message : error)}</p>)}
    {mutationError && <p className="pipeline-error" role="alert">{mutationError.message}</p>}
    {message && <p className="pipeline-help" role="status">{message}</p>}
    {dirty && <p className="pipeline-help">Authored changes are pending validation. The canvas shows the last validated graph.</p>}
    {readOnly && nodes.data && <p className="pipeline-help">Run {nodes.data.run_id} · {nodes.data.status ?? 'Unknown'} · exact recipe {nodes.data.recipe_sha256.slice(0, 12)} · {branch}</p>}
    {!readOnly && <div className="pipeline-palette" aria-label="Function palette">
      {steps.data?.map(spec => <AppButton key={spec.kind} size="xs" disabled={!recipe || busy} onClick={() => {
        if (!recipe) return;
        let number = 1; while (recipe.steps.some(step => step.id === `${spec.kind}_${number}`)) number += 1;
        changeRecipe({ ...recipe, steps: [...recipe.steps, { id: `${spec.kind}_${number}`, kind: spec.kind, inputs: {}, messages: spec.mode === 'ai' ? [{ role: 'user', template: '' }] : [] }] });
        setSelectedNode(`${spec.kind}_${number}`);
      }}>{spec.kind} · {spec.mode}</AppButton>)}
    </div>}
    <div className="pipeline-workspace">
      {displayedGraph ? <PipelineCanvas graph={displayedGraph} layout={readOnly ? { positions: {} } : layout} readOnly={readOnly}
        onSelect={setSelectedNode} onMove={(nodeId, position) => setLayoutDraft(movedLayout(layout, nodeId, position))}
        onViewport={viewport => setLayoutDraft({ ...layout, viewport })} onConnect={connect} />
        : <div className="app-card p-4">{readOnly ? 'This thread has no frozen run yet. Use Design to prepare one.' : graphQuery.isPending ? 'Loading recipe graph…' : 'Select a configured starter.'}</div>}
      <NodeInspector key={`${selectedNode}:${mode}`} node={selected} graph={readOnly ? undefined : graph} recipe={displayedRecipe}
        stepId={selectedNode} spec={steps.data?.find(spec => spec.kind === displayedRecipe?.steps.find(step => step.id === selectedNode)?.kind)}
        runNode={progress} readOnly={readOnly} onChange={changeRecipe} onOpenReference={onOpenReference} />
    </div>
    {!readOnly && recipe && <details><summary>Shared prompt blocks and exact materials</summary>
      <div className="pipeline-inspector">
        <JsonField label="Shared prompt blocks" value={recipe.blocks ?? {}} onChange={blocks => changeRecipe({ ...recipe, blocks })} />
        <JsonField label="Exact material references" value={recipe.materials ?? {}} onChange={materials => changeRecipe({ ...recipe, materials })} />
        <JsonField label="Saved result aliases and declared types" value={recipe.external_inputs ?? {}} onChange={external_inputs => changeRecipe({ ...recipe, external_inputs })} />
        {recipe.block_sources?.length ? <pre>{JSON.stringify(recipe.block_sources, null, 2)}</pre> : null}
      </div>
    </details>}
    {!readOnly && threadId && <>
      <div className="pipeline-run-settings">
        <label>Run instruction<input className="app-input" value={instruction ?? thread.data?.intent ?? ''} onChange={event => { setInstruction(event.target.value); setPreview(undefined); }} /></label>
        <label>Document IDs<input className="app-input" value={documentIds ?? thread.data?.document_ids?.join(', ') ?? ''} onChange={event => { setDocumentIds(event.target.value); setPreview(undefined); }} /></label>
        <label>Model and connection<select className="app-input" value={modelKey} onChange={event => { setModelKey(event.target.value); setPreview(undefined); }}>
          <option value="">Configured run default</option>{models.data?.models.map(model => <option key={`${model.connection_id}:${model.provider}:${model.provider_model_id}`}
            value={`${model.connection_id}:${model.provider}:${model.provider_model_id}`} disabled={!model.is_available}>{model.display_name} · {model.connection_label}{model.is_available ? '' : ' (unavailable)'}</option>)}
        </select></label>
        <AppButton disabled={busy || dirty || !recipe || !thread.data} onClick={() => prepare.mutate()}>Preview frozen inputs</AppButton>
        <AppButton variant="primary" disabled={busy || !preview} onClick={() => start.mutate()}>Start exact preview</AppButton>
        {thread.data && <AppButton disabled={busy} onClick={() => { setPreview(undefined); void thread.refetch(); }}>Refresh thread</AppButton>}
      </div>
      {Object.keys(recipe?.external_inputs ?? {}).length > 0 && <details><summary>Exact saved result bindings</summary>
        <JsonField label="Input references keyed by external alias" value={inputReferences} onChange={value => { setInputReferences(value); setPreview(undefined); }} />
      </details>}
      {preview && <details open><summary>Frozen preview · {preview.prepared.input_sha256.slice(0, 12)}</summary>
        <p className="pipeline-help">{preview.prepared.documents.length} exact documents · {preview.prepared.steps.length} functions · {preview.prepared.selection?.model ?? 'Computed / person only'} · no execution dispatched</p>
        <pre className="pipeline-help">{JSON.stringify({ documents: preview.prepared.documents.map(item => item.document), snapshot: preview.prepared.snapshot,
          bound_inputs: Object.fromEntries(Object.entries(preview.prepared.bound_inputs ?? {}).map(([alias, result]) => [alias, result.reference])), limits: preview.prepared.limits }, null, 2)}</pre>
      </details>}
    </>}
  </section>;
}
