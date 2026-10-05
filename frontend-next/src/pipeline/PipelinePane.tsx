import type { InternalLinkEvent } from "../ui/internalLink";
import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { type Connection } from '@xyflow/react';
import { api, requireData } from '../api/client';
import { runKeys, refreshRun } from '../api/queryKeys';
import { useAuth } from '../auth';
import AppButton from '../ui/AppButton';
import PipelineCanvas from './PipelineCanvas';
import NodeInspector, { JsonField } from './NodeInspector';
import { bindPort, compatibleProducers, movedLayout, recipeContent, type OpenReference, type Recipe, type RecipeGraph, type Schema } from './graph';
import './pipeline.css';
import DocumentSelection from '../sources/DocumentSelection';
import { documentQuery } from '../documents/useDocument';
import type { DocumentIdentity } from '../sources/references';
import { BatchPanel } from '../publication';
import ReferenceChip from '../threads/ReferenceChip';
import { recipeChoiceKey } from '../threads/recipeChoices';

export interface PipelinePaneProps {
  threadId?: string;
  recipeId?: string;
  runId?: string;
  onRunChange?: (runId?: string) => void;
  branch: string;
  onOpenReference: (reference: OpenReference, event?: InternalLinkEvent) => void;
  corpusId?: string;
  vocabulary?: Schema['CorpusVocabulary'];
  modelAuthority?: Schema['ArtifactRef'];
  release?: Schema['ExtractionReleaseView'];
  resultSeed?: Schema['ArtifactRef'];
  onOpenThread?: (threadId: string) => void;
}

type RunCommand = Pick<Schema['RunRecipe'], 'thread_id' | 'expected_revision' | 'recipe_id' | 'recipe' | 'recipe_source' | 'intent' | 'document_ids' | 'input_references' | 'selection' | 'automation' | 'temperature' | 'context_choice' | 'context_reference'>;
type MutationTicket = { generation: number; signature: string };
type Captured<T> = { ticket: MutationTicket; command: T };

export default function PipelinePane({ threadId, recipeId, runId: requestedRunId, onRunChange, branch, onOpenReference, corpusId, vocabulary, modelAuthority, release, resultSeed, onOpenThread }: PipelinePaneProps) {
  const { account } = useAuth();
  const queries = useQueryClient();
  const [mode, setMode] = useState<'design' | 'run'>(threadId ? 'run' : 'design');
  const [chosenRecipe, setChosenRecipe] = useState(recipeId ?? '');
  const [personalCommit, setPersonalCommit] = useState<string>();
  const [configuredCommit, setConfiguredCommit] = useState<string>();
  const [savedRepository, setSavedRepository] = useState<string>();
  const [savedBlob, setSavedBlob] = useState<string>();
  const [draft, setDraft] = useState<Recipe>();
  const [validated, setValidated] = useState<RecipeGraph>();
  const [selectedNode, setSelectedNode] = useState<string>();
  const [localRunId, setLocalRunId] = useState('');
  const runId = requestedRunId ?? localRunId;
  const [layoutDraft, setLayoutDraft] = useState<Schema['RecipeLayout']>();
  const [copyId, setCopyId] = useState('');
  const [modelKey, setModelKey] = useState('');
  const [recordedSelection, setRecordedSelection] = useState<Schema['CompletionSelection'] | null>();
  const [recordedAutomation, setRecordedAutomation] = useState<Schema['AutomationPolicy']>();
  const [recordedTemperature, setRecordedTemperature] = useState<number | null>();
  const [seededRunId, setSeededRunId] = useState<string>();
  const [instruction, setInstruction] = useState<string>();
  const [documentIds, setDocumentIds] = useState<string>();
  const [contextChoice, setContextChoice] = useState<Schema['WorkflowContextChoice']>();
  const [recordedContextReference, setRecordedContextReference] = useState<Schema['ArtifactRef']>();
  const [choosingMaterials, setChoosingMaterials] = useState(false);
  const [choosingPrimary, setChoosingPrimary] = useState(false);
  const [inputReferences, setInputReferences] = useState<NonNullable<Schema['RunRecipe']['input_references']>>({});
  const [preview, setPreview] = useState<{ prepared: Schema['RunPreview']; request: Captured<RunCommand> }>();
  const [message, setMessage] = useState('');
  const [resultAlias, setResultAlias] = useState('');
  const seedKey = JSON.stringify(resultSeed ?? null);
  const hasResultSeed = !!resultSeed;
  const createdSeedThread = useRef<{ id: string; seedKey: string; branch: string } | undefined>(undefined);
  useEffect(() => {
    if (hasResultSeed && threadId && createdSeedThread.current?.id === threadId
      && createdSeedThread.current.seedKey === seedKey && createdSeedThread.current.branch === branch) {
      createdSeedThread.current = undefined;
      return;
    }
    setChosenRecipe(recipeId ?? ''); setMode(threadId ? 'run' : 'design'); setLocalRunId('');
    setPersonalCommit(undefined); setConfiguredCommit(undefined); setSavedRepository(undefined); setSavedBlob(undefined);
    setDraft(undefined); setValidated(undefined); setSelectedNode(undefined); setLayoutDraft(undefined);
    setPreview(undefined); setInstruction(undefined); setDocumentIds(undefined); setInputReferences({}); setMessage('');
    setModelKey(''); setRecordedSelection(undefined); setRecordedAutomation(undefined); setRecordedTemperature(undefined);
    setSeededRunId(undefined);
    setContextChoice(undefined); setChoosingMaterials(false); setChoosingPrimary(false);
    setRecordedContextReference(undefined);
    setResultAlias(''); createdSeedThread.current = undefined;
  }, [recipeId, threadId, branch, requestedRunId, seedKey, hasResultSeed]);

  const starters = useQuery({ queryKey: ['pipeline-starters', branch], enabled: mode === 'design', queryFn: async () =>
    requireData(await api.GET('/api/pipelines/starters')) });
  const thread = useQuery({ queryKey: runKeys.status(account?.id, threadId), enabled: !!threadId,
    queryFn: async () => requireData(await api.GET('/api/runs/{thread_id}', { params: { path: { thread_id: threadId! } } })),
    refetchInterval: mode === 'run' ? 5000 : false });
  const availableStarters = starters.data?.items.filter(item => !resultSeed
    || Object.values(item.prompt_set.external_inputs ?? {}).some(kind => kind === '*' || kind === resultSeed.kind)) ?? [];
  const id = chosenRecipe || recipeId || thread.data?.recipe_id || (!resultSeed ? availableStarters[0]?.id : '') || '';
  const graphQuery = useQuery({ queryKey: ['pipeline-graph', id, personalCommit, savedRepository, branch, configuredCommit], enabled: !!id && mode === 'design',
    queryFn: async () => requireData(await api.GET('/api/recipes/{recipe_id}/graph',
      { params: { path: { recipe_id: id }, query: { personal_commit: personalCommit, repository: savedRepository, commit_sha: configuredCommit } } })) });
  const layoutQuery = useQuery({ queryKey: ['pipeline-layout', id, personalCommit, savedRepository, branch, configuredCommit], enabled: !!id && mode === 'design',
    queryFn: async () => requireData(await api.GET('/api/recipes/{recipe_id}/layout',
      { params: { path: { recipe_id: id }, query: { personal_commit: personalCommit, repository: savedRepository, commit_sha: configuredCommit } } })) });
  const nodes = useQuery({ queryKey: runKeys.nodes(account?.id, threadId, runId || undefined), enabled: !!threadId && (!!runId || !!thread.data?.prepared),
    queryFn: async () => requireData(await api.GET('/api/runs/{thread_id}/nodes',
      { params: { path: { thread_id: threadId! }, query: { run_id: runId || undefined } } })),
    refetchInterval: mode === 'run' && !runId ? 3000 : false });
  const recording = useQuery({ queryKey: runKeys.recording(account?.id, threadId, nodes.data?.run_id, thread.data?.revision), enabled: !!threadId && !!nodes.data,
    queryFn: async () => requireData(await api.GET('/api/runs/{thread_id}/recording',
      { params: { path: { thread_id: threadId! }, query: { run_id: nodes.data!.run_id } } })) });
  const steps = useQuery({ queryKey: ['pipeline-step-catalogue'], enabled: mode === 'design', queryFn: async () => requireData(await api.GET('/api/steps')) });
  const models = useQuery({ queryKey: ['pipeline-model-catalogue'], enabled: mode === 'design',
    queryFn: async () => requireData(await api.GET('/api/models/catalog', { params: { query: { text_generation_only: true } } })) });
  const batchCapabilities = useQuery({ queryKey: ['thread-capabilities', account?.id], enabled: mode === 'design' && !!release,
    queryFn: async () => requireData(await api.GET('/api/threads/capabilities')) });
  const selectedModel = models.data?.models.find(model => model.selection && JSON.stringify(model.selection) === modelKey);
  const unavailableSelection = !!modelKey && (!selectedModel?.is_available || !selectedModel.selection);
  const effectiveContextChoice = contextChoice ?? thread.data?.context_choice ?? undefined;
  const contextReference = resultSeed ? resultSeed.origin ? resultSeed : undefined : recordedContextReference;
  const materialReferences = effectiveContextChoice?.materials ?? {};
  const projectCorpus = corpusId ?? recording.data?.prepared.documents[0]?.document.corpus_id ?? thread.data?.documents?.[0]?.corpus_id;

  const graph = validated ?? graphQuery.data;
  const recipe = draft ?? graph?.recipe;
  const compatibleAliases = Object.entries(recipe?.external_inputs ?? {}).filter(([, kind]) => resultSeed && (kind === '*' || kind === resultSeed.kind)).map(([alias]) => `external.${alias}`);
  const starterKey = (item: Schema['PromptStarter']) => resultSeed ? recipeChoiceKey(item) : JSON.stringify([item.prompt_set.source.repository, item.id]);
  const selectedStarter = availableStarters.find(item => item.id === id && item.source.repository === (savedRepository ?? recipe?.source.repository ?? item.source.repository)
    && item.source.commit_sha === (personalCommit ?? configuredCommit ?? recipe?.source.commit_sha ?? item.source.commit_sha));
  const seedBound = !!resultSeed && compatibleAliases.includes(resultAlias);
  const effectiveInputReferences = seedBound ? { ...inputReferences, [resultAlias]: resultSeed } : inputReferences;
  const authority = contextReference ? undefined : modelAuthority ?? release?.result_reference;
  const modelAlias = Object.hasOwn(recipe?.external_inputs ?? {}, 'model');
  const authorityBound = !!authority && JSON.stringify(inputReferences['external.model']) === JSON.stringify(authority);
  const releasedBinding = authorityBound && authority?.kind === 'release';
  const sourceIds = contextReference ? [] : (documentIds ?? thread.data?.document_ids?.join(', ') ?? '').split(',').map(value => value.trim()).filter(Boolean);
  const effectiveIntent = instruction ?? thread.data?.intent ?? '';
  const dirty = !!recipe && !!graph && recipeContent(recipe) !== recipeContent(graph.recipe);
  const unsaved = !!graph && graph.semantic_sha256 !== graphQuery.data?.semantic_sha256;
  const layout = layoutDraft ?? layoutQuery.data?.layout ?? { positions: {} };
  const readOnly = mode === 'run';
  const displayedRecipe = readOnly ? recording.data?.prepared.recipe : recipe;
  const displayedGraph = readOnly ? nodes.data : graph;
  const selected = displayedGraph && ('recipe' in displayedGraph ? displayedGraph.nodes : [...displayedGraph.inputs, ...displayedGraph.nodes])
    .find(node => node.id === selectedNode);
  const progress = readOnly ? nodes.data?.nodes.find(node => node.id === selectedNode) : undefined;
  const failures = [readOnly ? null : starters.error, mode === 'design' ? graphQuery.error : nodes.error, thread.error,
    readOnly ? recording.error : layoutQuery.error, readOnly ? null : steps.error, readOnly ? null : models.error].filter(Boolean);

  const signature = JSON.stringify({ ownerId: account?.id, threadId, recipeId, branch, id, mode, runId, personalCommit, configuredCommit, savedRepository, savedBlob, copyId,
    recipe, threadRevision: thread.data?.revision, instruction: instruction ?? thread.data?.intent,
    documents: documentIds ?? thread.data?.document_ids, inputReferences: effectiveInputReferences, resultSeed, resultAlias, modelKey, catalogueSelection: selectedModel?.selection, catalogueAvailable: selectedModel?.is_available,
    recordedSelection, recordedAutomation, recordedTemperature, contextChoice: effectiveContextChoice, contextReference, authority, release });
  const generation = useRef(0);
  const currentSignature = useRef(signature);
  useLayoutEffect(() => {
    if (currentSignature.current !== signature) {
      currentSignature.current = signature; generation.current += 1; setPreview(undefined);
    }
  }, [signature]);
  useLayoutEffect(() => () => { generation.current += 1; currentSignature.current = ''; }, []);
  function invalidate() { generation.current += 1; setPreview(undefined); }
  function capture<T>(command: T): Captured<T> {
    return { ticket: { generation: generation.current, signature }, command: structuredClone(command) };
  }
  function current(ticket: MutationTicket) {
    return ticket.generation === generation.current && ticket.signature === currentSignature.current;
  }
  const activePreview = preview && preview.request.ticket.signature === signature && current(preview.request.ticket) ? preview : undefined;
  const resolveMaterial = useMutation({ mutationFn: async (request: Captured<DocumentIdentity>) => {
    if (!current(request.ticket)) throw new Error('Run inputs changed. Select the supporting document again.');
    if (projectCorpus && request.command.corpus_id !== projectCorpus) throw new Error(`Choose a document from the project corpus ${projectCorpus}.`);
    return queries.fetchQuery(documentQuery(request.command, branch));
  }, onSuccess: (view, request) => {
    if (!current(request.ticket)) return;
    const reference = view.source.revision.document;
    if (Object.values(materialReferences).some(item => JSON.stringify(item) === JSON.stringify(reference))) return;
    let number = 1;
    while (`supporting_${number}` in materialReferences || `supporting_${number}` in (recipe?.materials ?? {})) number += 1;
    invalidate(); setContextChoice({ ...effectiveContextChoice, materials: { ...materialReferences, [`supporting_${number}`]: reference } });
  } });

  function changeRecipe(value: Recipe) { invalidate(); setDraft(value); setMessage(''); }
  function choose(value: string, source?: Schema['PromptSource']) {
    invalidate(); setChosenRecipe(value); setPersonalCommit(source?.scope === 'personal' ? source.commit_sha : undefined);
    setConfiguredCommit(source?.scope === 'default' ? source.commit_sha : undefined); setSavedRepository(source?.repository); setSavedBlob(undefined); setDraft(undefined); setValidated(undefined);
    setSelectedNode(undefined); setLayoutDraft(undefined); setPreview(undefined); setCopyId(''); setMessage('');
    setRecordedSelection(undefined); setRecordedAutomation(undefined); setRecordedTemperature(undefined); setModelKey('');
    setSeededRunId(nodes.data?.run_id);
    setResultAlias('');
  }
  const validate = useMutation({ mutationFn: async (request: Captured<{ id: string; content: string; personalCommit?: string; repository?: string; commitSha?: string }>) => {
    if (!current(request.ticket)) throw new Error('Recipe selection changed. Validate the current recipe.');
    const command = request.command;
    return requireData(await api.POST('/api/recipes/{recipe_id}/validate', {
      params: { path: { recipe_id: command.id } }, body: { content: command.content, personal_commit: command.personalCommit, repository: command.repository, commit_sha: command.commitSha },
    }));
  }, onSuccess: (result, request) => {
    if (!current(request.ticket)) return;
    invalidate(); setValidated(result); setDraft(result.recipe); setMessage('Recipe is valid. No model calls were made.');
  } });
  const canUpdatePersonal = !!personalCommit && !!savedBlob;
  const save = useMutation({ mutationFn: async (request: Captured<{ target: string; repository: string; content: string; blob?: string | null }>) => {
    if (!current(request.ticket)) throw new Error('Recipe selection changed. Save the current recipe.');
    const command = request.command;
    if (!/^[a-z][a-z0-9_-]*$/.test(command.target)) throw new Error('Choose a personal recipe ID using lowercase letters, digits, underscores or hyphens.');
    return requireData(await api.PUT('/api/pipelines/personal/{set_id}', {
      params: { path: { set_id: command.target }, query: { repository: command.repository } },
      body: { content: command.content, expected_blob_sha: command.blob },
    }));
  }, onSuccess: (result, request) => {
    void queries.invalidateQueries({ queryKey: ['pipeline-starters'] });
    if (!current(request.ticket)) return;
    invalidate(); setConfiguredCommit(undefined);
    setChosenRecipe(result.set_id); setPersonalCommit(result.source.commit_sha); setSavedRepository(result.source.repository); setSavedBlob(result.blob_sha);
    setDraft(undefined); setValidated(undefined); setMessage('Personal recipe saved at an exact Git revision.');
  } });
  const saveLayout = useMutation({ mutationFn: async (request: Captured<{ id: string; personalCommit?: string; repository?: string; commitSha?: string; branch: string; layout: Schema['RecipeLayout']; revision: number; semanticSha256: string }>) => {
    if (!current(request.ticket)) throw new Error('Recipe selection changed. Save layout for the current recipe.');
    const command = request.command;
    return requireData(await api.PUT('/api/recipes/{recipe_id}/layout', {
      params: { path: { recipe_id: command.id }, query: { personal_commit: command.personalCommit, repository: command.repository, commit_sha: command.commitSha } },
      body: { layout: command.layout, expected_revision: command.revision, semantic_sha256: command.semanticSha256 },
    }));
  }, onSuccess: (result, request) => {
    const command = request.command;
    queries.setQueryData(['pipeline-layout', command.id, command.personalCommit, command.repository, command.branch, command.commitSha], result);
    if (!current(request.ticket) || JSON.stringify(layout) !== JSON.stringify(command.layout)) return;
    setLayoutDraft(undefined); setMessage('Layout saved. Recipe content is unchanged.');
  } });
  const createIdentity = useRef<{ signature: string; id: string } | undefined>(undefined);
  const createThread = useMutation({ mutationFn: async (request: Captured<Schema['StartIntent']>) => {
    if (!current(request.ticket)) throw new Error('Inputs changed. Create a thread for the current recipe and sources.');
    return requireData(await api.POST('/api/threads', { body: request.command }));
  }, onSuccess: (created, request) => {
    void queries.invalidateQueries({ queryKey: ['threads'] });
    if (current(request.ticket)) {
      createIdentity.current = undefined;
      if (resultSeed) createdSeedThread.current = { id: created._id, seedKey, branch };
      onOpenThread?.(created._id);
    }
  } });
  function prepareRequest(): Captured<RunCommand> {
    if (!threadId || !thread.data || !recipe || dirty || unsaved) throw new Error('Select a matching thread and save authored recipe changes before previewing.');
    if (recipe.id !== thread.data.recipe_id) throw new Error(`Select a thread for ${recipe.id} before previewing.`);
    if (unavailableSelection) throw new Error('Choose an available model and connection before previewing.');
    if (resultSeed && !seedBound) throw new Error('Choose a compatible saved-result input.');
    if (authority && modelAlias && !authorityBound) throw new Error('Bind the selected exact model authority before previewing.');
    if (authority?.kind === 'candidate' && sourceIds.length !== 1) throw new Error('A pilot journal requires one primary source. Use another journal for each additional pilot source.');
    return capture({
      thread_id: threadId, expected_revision: thread.data.revision, recipe_id: id,
      ...(!releasedBinding ? { recipe, recipe_source: recipe.source } : {}),
      intent: instruction ?? thread.data.intent ?? '',
      document_ids: sourceIds,
      input_references: effectiveInputReferences,
      selection: selectedModel?.selection ?? null,
      automation: recordedAutomation, temperature: recordedTemperature,
      context_choice: contextReference ? undefined : effectiveContextChoice,
      ...(contextReference ? { context_reference: contextReference } : {}),
    });
  }
  const prepare = useMutation({ mutationFn: async (request: Captured<RunCommand>) => {
    if (!current(request.ticket)) throw new Error('Run inputs changed. Preview the current inputs.');
    return requireData(await api.POST('/api/runs/preview', { body: request.command }));
  }, onSuccess: (prepared, request) => {
    if (!current(request.ticket)) return;
    setPreview({ prepared, request }); setMessage('Inputs and execution policy frozen for review. Preview did not dispatch a model call.');
  } });
  const start = useMutation({ mutationFn: async (request: Captured<{ body: RunCommand & Pick<Schema['RunRecipe'], 'expected_prepared_sha256'>; branch: string }>) => {
    if (!current(request.ticket)) throw new Error('Run inputs changed. Preview the current inputs before starting.');
    return requireData(await api.POST('/api/runs', { body: request.command.body }));
  }, onSuccess: (result, request) => {
    queries.setQueryData(runKeys.status(account?.id, request.command.body.thread_id), result);
    void refreshRun(queries, account?.id, request.command.body.thread_id);
    if (!current(request.ticket)) return;
    invalidate(); setLocalRunId(''); onRunChange?.(); setMode('run');
  } });
  const mutations = [validate, save, saveLayout, prepare, start, createThread];
  const mutationError = mutations.find(mutation => mutation.error && mutation.variables && current(mutation.variables.ticket))?.error;
  const busy = mutations.some(mutation => mutation.isPending && mutation.variables && current(mutation.variables.ticket));

  const expectedRecordingRunId = runId || thread.data?.prepared?.run_id;
  const exactRecordingReady = !!expectedRecordingRunId && recording.data?.prepared.run_id === expectedRecordingRunId && nodes.data?.run_id === expectedRecordingRunId;
  function openDesign() {
    if (mode === 'design') return;
    invalidate();
    const frozen = exactRecordingReady ? recording.data?.prepared : undefined;
    if (frozen && seededRunId !== frozen.run_id) {
      setChosenRecipe(frozen.recipe.id); setDraft(structuredClone(frozen.recipe)); setValidated(undefined); setSavedBlob(undefined);
      setSavedRepository(frozen.recipe.source.repository);
      setPersonalCommit(frozen.recipe.source.scope === 'personal' ? frozen.recipe.source.commit_sha : undefined);
      setConfiguredCommit(frozen.recipe.source.scope === 'default' ? frozen.recipe.source.commit_sha : undefined);
      setInputReferences(Object.fromEntries(Object.entries(frozen.bound_inputs ?? {}).map(([alias, result]) => [alias, result.reference])));
      setDocumentIds(frozen.documents.map(source => source.document.document_id).join(', '));
      setContextChoice(frozen.context_choice ?? undefined);
      setRecordedContextReference(frozen.context_reference ?? undefined);
      setRecordedSelection(frozen.selection); setRecordedAutomation(frozen.automation); setRecordedTemperature(frozen.temperature);
      setModelKey(frozen.selection ? JSON.stringify(frozen.selection) : '');
      setSelectedNode(undefined); setLayoutDraft(undefined); setCopyId('');
      setSeededRunId(frozen.run_id);
    } else if (!frozen && thread.data?.recipe_source) {
      const source = thread.data.recipe_source;
      setChosenRecipe(thread.data.recipe_id); setSavedRepository(source.repository);
      setPersonalCommit(source.scope === 'personal' ? source.commit_sha : undefined);
      setConfiguredCommit(source.scope === 'default' ? source.commit_sha : undefined);
    }
    setMode('design'); setMessage(frozen ? 'Starting from the exact recorded recipe and result bindings.' : '');
  }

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
      <AppButton variant={!readOnly ? 'primary' : 'secondary'} disabled={readOnly && !!(thread.data?.prepared || runId) && !exactRecordingReady} onClick={openDesign}>Design</AppButton>
      <AppButton variant={readOnly ? 'primary' : 'secondary'} disabled={!threadId} onClick={() => { invalidate(); setMode('run'); }}>Run</AppButton>
      {!readOnly ? <select className="app-input" aria-label="Recipe starter" value={resultSeed ? selectedStarter ? starterKey(selectedStarter) : '' : id ? JSON.stringify([savedRepository ?? recipe?.source.repository ?? availableStarters.find(item => item.id === id)?.prompt_set.source.repository, id]) : ''} onChange={event => {
        const chosen = availableStarters.find(item => starterKey(item) === event.target.value);
        choose(chosen?.id ?? '', chosen?.prompt_set.source);
      }}>
        {!starters.data?.items.some(item => item.id === id && item.prompt_set.source.repository === recipe?.source.repository) && id && <option value={JSON.stringify([savedRepository ?? recipe?.source.repository, id])}>{id}</option>}
        <option value="">Select starter</option>{availableStarters.map(item => <option key={starterKey(item)} value={starterKey(item)}>{item.display_name}</option>)}
      </select> : <select className="app-input" aria-label="Run revision" value={runId} onChange={event => { invalidate(); setLocalRunId(event.target.value); onRunChange?.(event.target.value || undefined); setSelectedNode(undefined); }}>
        <option value="">Latest recorded run</option>
        {thread.data?.items.filter(item => item.body.type === 'prepared').map(item => item.body.type === 'prepared' &&
          <option key={item.body.run_id} value={item.body.run_id}>{item.body.run_id}</option>)}
      </select>}
      {!readOnly && <>
        <AppButton disabled={busy || !recipe} onClick={() => recipe && validate.mutate(capture({ id, content: recipeContent(recipe),
          personalCommit: recipe.source.scope === 'personal' ? recipe.source.commit_sha : undefined,
          commitSha: recipe.source.scope === 'default' ? recipe.source.commit_sha : undefined, repository: recipe.source.repository }))}>Validate</AppButton>
        {!canUpdatePersonal && <input className="app-input" aria-label="Personal recipe ID" placeholder="Personal recipe ID" value={copyId} onChange={event => { invalidate(); setCopyId(event.target.value); }} />}
        <AppButton disabled={busy || dirty || !recipe || (!canUpdatePersonal && !copyId.trim())} onClick={() => recipe && save.mutate(capture({
          target: canUpdatePersonal ? id : copyId.trim(), repository: recipe.source.repository,
          content: recipeContent({ ...recipe, id: canUpdatePersonal ? id : copyId.trim() }), blob: canUpdatePersonal ? savedBlob : null,
        }))}>{canUpdatePersonal ? 'Save recipe' : 'Save personal copy'}</AppButton>
        <AppButton disabled={!layoutDraft || saveLayout.isPending || dirty || unsaved} onClick={() => graphQuery.data && saveLayout.mutate(capture({
          id, personalCommit, repository: savedRepository, commitSha: configuredCommit, branch, layout, revision: layoutQuery.data?.revision ?? 0,
          semanticSha256: graphQuery.data.semantic_sha256,
        }))}>Save layout</AppButton>
        {saveLayout.error && <AppButton onClick={() => { setLayoutDraft(undefined); void layoutQuery.refetch(); }}>Reload layout</AppButton>}
      </>}
    </header>
    {failures.map((error, ordinal) => <p key={ordinal} className="pipeline-error" role="alert">{String(error instanceof Error ? error.message : error)}</p>)}
    {mutationError && <p className="pipeline-error" role="alert">{mutationError.message}</p>}
    {message && <p className="pipeline-help" role="status">{message}</p>}
    {dirty && <p className="pipeline-help">Authored changes are pending validation. The canvas shows the last validated graph.</p>}
    {readOnly && nodes.data && <p className="pipeline-help">Run {nodes.data.run_id} · {nodes.data.status ?? 'Unknown'} · exact recipe {nodes.data.recipe_sha256.slice(0, 12)} · {branch}</p>}
    {!readOnly && resultSeed && <section className="app-panel p-3" aria-label="Saved result input">
      <ReferenceChip reference={resultSeed} onOpen={onOpenReference} />
      <p>{contextReference ? 'Recorded context is preserved. ' : ''}Review and acceptance are separate steps.</p>
      <label>Saved-result input<select className="app-input" value={resultAlias} disabled={busy || !recipe} onChange={event => { invalidate(); setResultAlias(event.target.value); }}>
        <option value="">Choose input</option>{compatibleAliases.map(alias => <option key={alias} value={alias}>{alias} · {recipe?.external_inputs?.[alias.replace(/^external\./, '')]}</option>)}
      </select></label>
      {starters.data && availableStarters.length === 0 && <p>No configured pipeline declares an input for {resultSeed.kind}.</p>}
      {recipe && <details><summary>Selected recipe source</summary>
        {selectedStarter?.description && <p>{selectedStarter.description}</p>}
        <p>{recipe.source.repository} · {recipe.source.path} · {recipe.source.commit_sha}</p>
      </details>}
    </section>}
    {!readOnly && recordedContextReference && !resultSeed && <section className="app-panel p-3" aria-label="Recorded context">
      <ReferenceChip reference={recordedContextReference} onOpen={onOpenReference} /><p>Recorded context is preserved.</p>
    </section>}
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
    {!readOnly && <>
      <div className="pipeline-run-settings">
        <label>Run instruction<input className="app-input" value={instruction ?? thread.data?.intent ?? ''} onChange={event => { invalidate(); setInstruction(event.target.value); }} /></label>
        {!contextReference && <>
        <label>Document IDs<input className="app-input" value={documentIds ?? thread.data?.document_ids?.join(', ') ?? ''} onChange={event => { invalidate(); setDocumentIds(event.target.value); }} /></label>
        <AppButton disabled={busy} onClick={() => setChoosingPrimary(value => !value)}>Choose primary sources</AppButton>
        {authority && <div className="app-panel p-3">
          <p>Selected {authority.kind}: <code>{authority.sha256}</code></p>
          <AppButton disabled={busy || !modelAlias || authorityBound} onClick={() => { invalidate(); setInputReferences(previous => ({ ...previous, 'external.model': structuredClone(authority) })); }}>Bind selected model authority</AppButton>
          {!modelAlias && <p>This recipe has no declared external.model input. Choose an extraction recipe or a saved personal pilot recipe with that input.</p>}
          {authority.kind === 'candidate' && <p>Run one primary source per pilot journal. Add an explicit human review tail in the recipe editor and save the personal recipe before running.</p>}
          {releasedBinding && <p>The preview uses the release's frozen recipe bytes. The selected recipe ID must match that reviewed recipe.</p>}
        </div>}
        <p>Document IDs are primary sources. Supporting references below add context without changing a primary source revision.</p>
        <ul>{Object.entries(materialReferences).map(([alias, reference]) => <li key={alias}>{alias}: {reference.document_id} · {reference.revision}
          <AppButton disabled={busy} size="xs" onClick={() => { const remaining = { ...materialReferences }; delete remaining[alias]; invalidate(); setContextChoice({ ...effectiveContextChoice, materials: remaining }); }}>Remove supporting {reference.document_id}</AppButton>
        </li>)}</ul>
        <AppButton disabled={busy || resolveMaterial.isPending} onClick={() => setChoosingMaterials(value => !value)}>Choose supporting documents</AppButton>
        {resolveMaterial.error && <p role="alert">{resolveMaterial.error.message}</p>}
        </>}
        <label>Model and connection<select className="app-input" value={modelKey} onChange={event => { invalidate(); setModelKey(event.target.value); setRecordedSelection(undefined); }}>
          <option value="">Choose model and connection</option>
          {recordedSelection && !selectedModel &&
            <option value={modelKey} disabled>{recordedSelection.model} · recorded; choose an available connection</option>}
          {models.data?.models.map(model => <option key={`${model.connection_id}:${model.provider}:${model.provider_model_id}`}
            value={model.selection ? JSON.stringify(model.selection) : `${model.connection_id}:${model.provider}:${model.provider_model_id}`} disabled={!model.is_available || !model.selection}>{model.display_name} · {model.connection_label}{model.is_available ? '' : ' (unavailable)'}</option>)}
        </select></label>
        <label><input type="checkbox" checked={recordedAutomation?.automatic_acceptance ?? false} onChange={event => { invalidate(); setRecordedAutomation({ ...recordedAutomation, automatic_acceptance: event.target.checked }); }} />Automatically accept fully valid results under the selected authority</label>
        {(!thread.data || recipe?.id !== thread.data.recipe_id) && <AppButton disabled={busy || dirty || unsaved || !recipe || !onOpenThread || (!!resultSeed && !seedBound) || (authority?.kind === 'candidate' && sourceIds.length !== 1)} onClick={() => {
          if (!recipe) return;
          if (createIdentity.current?.signature !== signature) createIdentity.current = { signature, id: `thread_${crypto.randomUUID().replace(/-/g, '')}` };
          createThread.mutate(capture({ thread_id: createIdentity.current.id, recipe_id: recipe.id, recipe_source: recipe.source, branch,
            intent: effectiveIntent, document_ids: sourceIds, context_choice: contextReference ? undefined : effectiveContextChoice }));
        }}>Create thread for selected recipe</AppButton>}
        <AppButton disabled={busy || resolveMaterial.isPending || dirty || unsaved || unavailableSelection || !recipe || !thread.data || recipe.id !== thread.data.recipe_id || (!!resultSeed && !seedBound) || (!!authority && modelAlias && !authorityBound)} onClick={() => {
          try { prepare.mutate(prepareRequest()); } catch (error) { setMessage(error instanceof Error ? error.message : 'Review the run inputs.'); }
        }}>Preview frozen inputs</AppButton>
        <AppButton variant="primary" disabled={busy || resolveMaterial.isPending || !activePreview} onClick={() => activePreview && start.mutate(capture({
          body: { ...activePreview.request.command, expected_prepared_sha256: activePreview.prepared.input_sha256 }, branch,
        }))}>Start exact preview</AppButton>
        {thread.data && <AppButton disabled={busy} onClick={() => { invalidate(); void thread.refetch(); }}>Refresh thread</AppButton>}
      </div>
      {choosingPrimary && <DocumentSelection corpusId={projectCorpus} vocabulary={vocabulary} onSelect={reference => {
        invalidate(); setDocumentIds([...new Set([...sourceIds, reference.document_id])].join(', '));
      }} />}
      {choosingMaterials && <DocumentSelection corpusId={projectCorpus} vocabulary={vocabulary} onSelect={reference => { invalidate(); resolveMaterial.mutate(capture(reference)); }} />}
      {Object.keys(recipe?.external_inputs ?? {}).length > 0 && <details><summary>Exact saved result bindings</summary>
        <JsonField label="Input references keyed by external alias" value={inputReferences} onChange={value => { invalidate(); setInputReferences(value); }} />
      </details>}
      {unsaved && <p className="pipeline-help">Save authored recipe changes before previewing the immutable source.</p>}
      {recipe && thread.data && recipe.id !== thread.data.recipe_id && <p className="pipeline-help">Select a thread for {recipe.id} to run this saved recipe.</p>}
      {activePreview && <details open><summary>Frozen preview · {activePreview.prepared.input_sha256.slice(0, 12)}</summary>
        <p className="pipeline-help">{activePreview.prepared.documents.length} exact documents · {activePreview.prepared.steps.length} functions · {activePreview.prepared.selection?.model ?? 'Computed / person only'} · no execution dispatched</p>
        {activePreview.prepared.preview_steps.map(step => <section key={step.step_id} aria-label={`Preview ${step.step_id}`}>
          <strong>{step.step_id}</strong> · {step.mode}
          {step.status === 'awaiting_output' && <p>Waiting for {step.awaiting_inputs?.join(', ')}; messages will use the recorded outputs.</p>}
          {step.status === 'no_model_call' && <p>This step makes no model call.</p>}
          {step.messages?.map((message, ordinal) => <details key={ordinal} open><summary>{message.role}</summary><pre className="thread-message-text">{message.content}</pre></details>)}
        </section>)}
        <pre className="pipeline-help">{JSON.stringify({ documents: activePreview.prepared.documents.map(item => item.document), snapshot: activePreview.prepared.snapshot,
          bound_inputs: Object.fromEntries(Object.entries(activePreview.prepared.bound_inputs ?? {}).map(([alias, result]) => [alias, result.reference])), context_reference: activePreview.prepared.context_reference, limits: activePreview.prepared.limits }, null, 2)}</pre>
      </details>}
      {releasedBinding && release && JSON.stringify(authority) === JSON.stringify(release.result_reference) && account && recipe && !dirty && !unsaved && <BatchPanel ownerId={account.id} maxDocuments={batchCapabilities.data?.max_batch_documents ?? 0}
        request={{ branch, recipe_id: recipe.id, document_ids: sourceIds, intent: effectiveIntent,
          release_sha256: release.release.release_sha256, candidate_sha256: release.release.candidate_sha256,
          selection: selectedModel?.selection ?? null, automation: recordedAutomation, context_choice: effectiveContextChoice }}
        onOpenThread={onOpenThread} onStarted={() => { void queries.invalidateQueries({ queryKey: ['threads'] }); }} />}
    </>}
  </section>;
}
