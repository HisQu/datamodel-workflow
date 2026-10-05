import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import PipelinePane, { type PipelinePaneProps } from './PipelinePane';
import { graph, document, result } from './fixtures';
import { recipeContent, type RecipeGraph, type Schema } from './graph';
import { runKeys } from '../api/queryKeys';
import { recipeChoiceKey } from '../threads/recipeChoices';

vi.hoisted(() => vi.stubEnv('VITE_API_BASE', 'http://localhost'));
vi.mock('../auth', () => ({ useAuth: () => ({ account: { id: 'owner', username: 'owner' } }) }));
vi.mock('./PipelineCanvas', () => ({ default: ({ onSelect }: { onSelect: (id: string) => void }) =>
  <button onClick={() => onSelect('revise')}>Inspect revise</button> }));

function deferred<T>() {
  let resolve: (value: T) => void = () => { throw new Error('Deferred not initialized'); };
  const promise = new Promise<T>(complete => { resolve = complete; });
  return { promise, resolve };
}
const secondGraph: RecipeGraph = { ...graph, recipe: { ...graph.recipe, id: 'second', source: { ...graph.recipe.source, commit_sha: 'b'.repeat(40) } } };
const prepared: Schema['PreparedRun'] = {
  run_id: 'old-run', input_sha256: 'e'.repeat(64), recipe_sha256: graph.semantic_sha256, recipe: graph.recipe,
  automation: { automatic_acceptance: false, human_steps: ['revise'] }, documents: [{ document, segments: [], source_id: 'letter', text: 'Source' }],
  limits: {}, scope: { owner_id: 'owner', project_id: 'p' }, snapshot: { commit_sha: 'f'.repeat(40), closure_sha256: '0'.repeat(64) },
  steps: graph.recipe.steps, bound_inputs: { 'external.prior': { reference: result, payload: { summary: 'Prior result' }, report: { valid: true } } },
  selection: { provider: 'test', model: 'recorded-model', connection_id: 'recorded-connection', connection_mode: 'local' }, temperature: 0.2,
};
function thread(id: string): Schema['RecipeThread'] {
  return { thread_id: id, recipe_id: 'design', owner_id: 'owner', project_id: 'p', branch: 'main', revision: id === 'one' ? 7 : 11,
    status: 'draft', intent: 'Original instruction', items: [], document_ids: ['letter-7'] };
}
function starters(): Schema['PromptStarterPage'] {
  return { omitted: [], items: [graph, secondGraph].map(item => ({ id: item.recipe.id, recipe_id: item.recipe.id,
    name: item.recipe.id, display_name: item.recipe.id, description: '', modified_status: 'verified', last_changed_at: null,
    components: [], prompt_set: item.recipe, source: item.recipe.source, result_types: ['model'] })) };
}
function json(payload: unknown) {
  if (payload !== null && typeof payload === 'object' && 'run_id' in payload && 'recipe' in payload) {
    return Response.json({ preview_steps: [], ...payload });
  }
  return Response.json(payload);
}
function mockHttp(handler?: (request: Request) => Response | undefined | Promise<Response | undefined>) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const request = new Request(input, init);
    const special = await handler?.(request);
    if (special) return special;
    const url = new URL(request.url);
    if (url.pathname === '/api/pipelines/starters') return json(starters());
    if (url.pathname === '/api/runs/one') return json(thread('one'));
    if (url.pathname === '/api/runs/two') return json(thread('two'));
    if (url.pathname.endsWith('/graph')) return json(url.pathname.includes('/second/') ? secondGraph : graph);
    if (url.pathname.endsWith('/layout')) return json({ revision: 0, semantic_sha256: graph.semantic_sha256, layout: { positions: {} } });
    if (url.pathname === '/api/steps') return json([{ kind: 'edit', mode: 'human', output: '*', needs: [], inputs: { target: { types: ['model'], required: true } } }]);
    if (url.pathname === '/api/models/catalog') return json({ models: [], connection_status: {}, provider_status: {}, default_model: null, default_provider: null, success: true, use_case: 'general' });
    throw new Error(`Unexpected request ${request.method} ${request.url}`);
  });
}
function mount(props: Partial<PipelinePaneProps> = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity }, mutations: { retry: false } } });
  const initial: PipelinePaneProps = { threadId: 'one', recipeId: 'design', branch: 'main', onOpenReference: vi.fn(), ...props };
  const tree = (value: PipelinePaneProps) => <QueryClientProvider client={client}><PipelinePane {...value} /></QueryClientProvider>;
  const view = render(tree(initial));
  return { client, rerender: (value: Partial<PipelinePaneProps>) => view.rerender(tree({ ...initial, ...value })) };
}
async function design() {
  await waitFor(() => expect(screen.getByRole('button', { name: 'Design' })).toBeEnabled());
  fireEvent.click(screen.getByRole('button', { name: 'Design' }));
  await waitFor(() => expect(screen.getByRole('button', { name: 'Preview frozen inputs' })).toBeEnabled());
}
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

describe('stored results use the canonical recipe preparation surface', () => {
  async function bindSeed() {
    await screen.findByRole('option', { name: 'design' });
    fireEvent.change(screen.getByLabelText('Recipe starter'), { target: { value: recipeChoiceKey(starters().items[0]) } });
    await screen.findByRole('option', { name: 'external.prior · model' });
    fireEvent.change(screen.getByLabelText('Saved-result input'), { target: { value: 'external.prior' } });
  }

  it('creates an empty journal, preserves new intent across creation, previews and starts the same exact result command', async () => {
    const original = structuredClone(result);
    const commands: { path: string; body: Schema['RunRecipe'] | Schema['StartIntent'] }[] = [];
    mockHttp(async request => {
      const path = new URL(request.url).pathname;
      if (path === '/api/runs/created') return json(thread('created'));
      if (request.method !== 'POST') return;
      const body = await request.json() as Schema['RunRecipe'] | Schema['StartIntent'];
      commands.push({ path, body });
      if (path === '/api/threads') return json({ _id: 'created' });
      if (path === '/api/runs/preview') return json({ ...prepared, context_reference: result });
      if (path === '/api/runs') return json(thread('created'));
    });
    const view = mount({ threadId: undefined, recipeId: undefined, resultSeed: result,
      onOpenThread: id => view.rerender({ threadId: id }) });
    expect(screen.getByLabelText('Recipe starter')).toHaveValue('');
    expect(screen.queryByLabelText('Document IDs')).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Choose supporting documents' })).not.toBeInTheDocument();
    await bindSeed();
    fireEvent.change(screen.getByLabelText('Run instruction'), { target: { value: 'Correct this recorded interpretation' } });
    fireEvent.click(screen.getByRole('button', { name: 'Create thread for selected recipe' }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Preview frozen inputs' })).toBeEnabled());
    expect(screen.getByLabelText('Run instruction')).toHaveValue('Correct this recorded interpretation');
    expect(screen.getByLabelText('Saved-result input')).toHaveValue('external.prior');
    fireEvent.click(screen.getByRole('button', { name: 'Preview frozen inputs' }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Start exact preview' })).toBeEnabled());
    fireEvent.click(screen.getByRole('button', { name: 'Start exact preview' }));
    await waitFor(() => expect(commands).toHaveLength(3));
    expect(commands.map(command => command.path)).toEqual(['/api/threads', '/api/runs/preview', '/api/runs']);
    expect(commands[0].body).toEqual({ thread_id: expect.any(String), recipe_id: 'design', recipe_source: graph.recipe.source,
      branch: 'main', intent: 'Correct this recorded interpretation', document_ids: [] });
    expect(commands[1].body).toMatchObject({ thread_id: 'created', expected_revision: 11, recipe_id: 'design', recipe_source: graph.recipe.source,
      intent: 'Correct this recorded interpretation', document_ids: [], input_references: { 'external.prior': result }, context_reference: result, selection: null });
    expect(commands[1].body).not.toHaveProperty('context_choice');
    expect(commands[1].body).not.toHaveProperty('bound_inputs');
    expect(commands[2].body).toEqual({ ...commands[1].body, expected_prepared_sha256: prepared.input_sha256 });
    expect(result).toEqual(original);
  });

  it('offers only compatible authored recipes and requires an input selection', async () => {
    mockHttp(request => {
      if (new URL(request.url).pathname !== '/api/pipelines/starters') return;
      const page = starters();
      return json({ ...page, items: [...page.items, { ...page.items[0], id: 'incompatible', recipe_id: 'incompatible', display_name: 'Wrong type',
        prompt_set: { ...graph.recipe, id: 'incompatible', external_inputs: { prior: 'annotations' } } }] });
    });
    mount({ threadId: undefined, recipeId: undefined, resultSeed: result, onOpenThread: vi.fn() });
    await screen.findByRole('option', { name: 'design' });
    expect(screen.queryByRole('option', { name: 'Wrong type' })).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Recipe starter'), { target: { value: recipeChoiceKey(starters().items[0]) } });
    await screen.findByRole('option', { name: 'external.prior · model' });
    expect(screen.getByRole('button', { name: 'Create thread for selected recipe' })).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Saved-result input'), { target: { value: 'external.prior' } });
    expect(screen.getByRole('button', { name: 'Create thread for selected recipe' })).toBeEnabled();
  });

  it('offers a wildcard external input for a different stored result type', async () => {
    const wildcard = { ...graph, recipe: { ...graph.recipe, external_inputs: { prior: '*' } } };
    mockHttp(request => {
      const path = new URL(request.url).pathname;
      if (path === '/api/pipelines/starters') return json({ omitted: [], items: [{ ...starters().items[0], prompt_set: wildcard.recipe }] });
      if (path.endsWith('/graph')) return json(wildcard);
    });
    mount({ threadId: undefined, recipeId: undefined, resultSeed: { ...result, kind: 'decision' }, onOpenThread: vi.fn() });
    await screen.findByRole('option', { name: 'design' });
    fireEvent.change(screen.getByLabelText('Recipe starter'), { target: { value: recipeChoiceKey(starters().items[0]) } });
    await screen.findByRole('option', { name: 'external.prior · *' });
    fireEvent.change(screen.getByLabelText('Saved-result input'), { target: { value: 'external.prior' } });
    expect(screen.getByRole('button', { name: 'Create thread for selected recipe' })).toBeEnabled();
  });

  it.each(['candidate', 'release'])('binds an originless %s without claiming historical context or inventing sources', async kind => {
    const reference: Schema['ArtifactRef'] = { kind, producer_id: 'immutable-authority', sha256: '8'.repeat(64) };
    const wildcard = { ...graph, recipe: { ...graph.recipe, external_inputs: { prior: '*' } } };
    let submitted: Schema['RunRecipe'] | undefined;
    mockHttp(async request => {
      const path = new URL(request.url).pathname;
      if (path === '/api/pipelines/starters') return json({ omitted: [], items: [{ ...starters().items[0], prompt_set: wildcard.recipe }] });
      if (path.endsWith('/graph')) return json(wildcard);
      if (path === '/api/runs/created') return json({ ...thread('created'), document_ids: [] });
      if (path === '/api/threads' && request.method === 'POST') return json({ _id: 'created' });
      if (path === '/api/runs/preview') { submitted = await request.json(); return json(prepared); }
    });
    const view = mount({ threadId: undefined, recipeId: undefined, resultSeed: reference, onOpenThread: id => view.rerender({ threadId: id }) });
    await screen.findByRole('option', { name: 'design' });
    fireEvent.change(screen.getByLabelText('Recipe starter'), { target: { value: recipeChoiceKey(starters().items[0]) } });
    await screen.findByRole('option', { name: 'external.prior · *' });
    fireEvent.change(screen.getByLabelText('Saved-result input'), { target: { value: 'external.prior' } });
    expect(screen.queryByText(/Recorded context is preserved/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Create thread for selected recipe' }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Preview frozen inputs' })).toBeEnabled());
    fireEvent.click(screen.getByRole('button', { name: 'Preview frozen inputs' }));
    await waitFor(() => expect(submitted).toBeDefined());
    expect(submitted).toMatchObject({ input_references: { 'external.prior': reference }, document_ids: [] });
    expect(submitted).not.toHaveProperty('context_reference');
  });

  it('ignores a late journal receipt after the selected result changes', async () => {
    const receipt = deferred<Response>();
    const opened = vi.fn();
    mockHttp(request => request.method === 'POST' && new URL(request.url).pathname === '/api/threads' ? receipt.promise : undefined);
    const view = mount({ threadId: undefined, recipeId: undefined, resultSeed: result, onOpenThread: opened });
    await bindSeed();
    fireEvent.click(screen.getByRole('button', { name: 'Create thread for selected recipe' }));
    view.rerender({ resultSeed: { ...result, sha256: '9'.repeat(64) } });
    await act(async () => { receipt.resolve(json({ _id: 'stale' })); });
    expect(opened).not.toHaveBeenCalled();
    expect(screen.getByLabelText('Recipe starter')).toHaveValue('');
  });
});

const authorityGraph: RecipeGraph = { ...graph, external_inputs: { model: '*' }, recipe: { ...graph.recipe,
  external_inputs: { model: '*' }, steps: [{ ...graph.recipe.steps[0], inputs: { target: 'external.model' } }] } };
const candidateReference: Schema['ArtifactRef'] = { kind: 'candidate', producer_id: 'published_candidate', sha256: '1'.repeat(64) };
const released: Schema['ExtractionReleaseView'] = { authority: 'released', release_authorized: true,
  result_reference: { kind: 'release', producer_id: 'approved_release', sha256: '2'.repeat(64) },
  release: { release_sha256: '3'.repeat(64), candidate_sha256: '4'.repeat(64), policy_sha256: '5'.repeat(64), mapping_sha256: '6'.repeat(64), publication_commit_sha: '7'.repeat(40) } };

describe('exact publication authority setup', () => {
  it('requires an explicit candidate binding and invalidates the preview when that authority changes', async () => {
    let submitted: Schema['RunRecipe'] | undefined;
    mockHttp(async request => {
      const path = new URL(request.url).pathname;
      if (path.endsWith('/graph')) return json(authorityGraph);
      if (path === '/api/runs/preview') { submitted = await request.json(); return json(prepared); }
    });
    const view = mount({ modelAuthority: candidateReference });
    fireEvent.click(screen.getByRole('button', { name: 'Design' }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Bind selected model authority' })).toBeEnabled());
    expect(screen.getByRole('button', { name: 'Preview frozen inputs' })).toBeDisabled();
    fireEvent.click(screen.getByRole('button', { name: 'Bind selected model authority' }));
    fireEvent.click(screen.getByRole('button', { name: 'Preview frozen inputs' }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Start exact preview' })).toBeEnabled());
    expect(submitted).toMatchObject({ input_references: { 'external.model': candidateReference }, recipe: authorityGraph.recipe,
      recipe_source: authorityGraph.recipe.source, document_ids: ['letter-7'] });
    expect(submitted).not.toHaveProperty('task');
    view.rerender({ modelAuthority: { ...candidateReference, sha256: '8'.repeat(64) } });
    expect(screen.getByRole('button', { name: 'Start exact preview' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Preview frozen inputs' })).toBeDisabled();
  });

  it('uses the release reference for a single run and immutable manifest hashes for a released batch without current source bytes', async () => {
    const commands: Record<string, unknown>[] = [];
    mockHttp(async request => {
      const path = new URL(request.url).pathname;
      if (path.endsWith('/graph')) return json(authorityGraph);
      if (path === '/api/threads/capabilities') return json({ max_batch_documents: 10 });
      if (path === '/api/runs/preview') { commands.push(await request.json()); return json(prepared); }
      if (path === '/api/batches/preview') { commands.push(await request.json()); return json({ task: 'extraction', prepared_input_sha256: '9'.repeat(64), items: [] }); }
      if (path === '/api/batches' && request.method === 'POST') { commands.push(await request.json()); return json({ batch_id: 'actual-batch', branch: 'main', task: 'extraction', total: 1, finished: 0, items: [], created_at: '' }); }
    });
    mount({ release: released, modelAuthority: released.result_reference });
    fireEvent.click(screen.getByRole('button', { name: 'Design' }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Bind selected model authority' })).toBeEnabled());
    fireEvent.click(screen.getByRole('button', { name: 'Bind selected model authority' }));
    fireEvent.click(screen.getByRole('button', { name: 'Preview frozen inputs' }));
    await waitFor(() => expect(commands).toHaveLength(1));
    expect(commands[0]).toMatchObject({ recipe_id: authorityGraph.recipe.id, input_references: { 'external.model': released.result_reference } });
    expect(commands[0]).not.toHaveProperty('recipe'); expect(commands[0]).not.toHaveProperty('recipe_source');
    const previewBatch = await screen.findByRole('button', { name: 'Preview batch' });
    await waitFor(() => expect(previewBatch).toBeEnabled()); fireEvent.click(previewBatch);
    fireEvent.click(await screen.findByRole('button', { name: 'Start previewed batch' }));
    await waitFor(() => expect(commands).toHaveLength(3));
    expect(commands[1]).toMatchObject({ recipe_id: authorityGraph.recipe.id, release_sha256: released.release.release_sha256, candidate_sha256: released.release.candidate_sha256 });
    expect(commands[1]).not.toHaveProperty('personal_prompt'); expect(commands[1]).not.toHaveProperty('task');
    expect(commands[2]).toEqual({ ...commands[1], batch_id: expect.stringMatching(/^batch_/), expected_prepared_sha256: '9'.repeat(64) });
  });

  it('creates a selected recipe journal through the existing endpoint without dispatch or task parameters', async () => {
    let submitted: Schema['StartIntent'] | undefined;
    const onOpenThread = vi.fn();
    const fetch = mockHttp(async request => {
      if (request.method === 'POST' && new URL(request.url).pathname === '/api/threads') { submitted = await request.json(); return json({ _id: 'actual-created-thread' }); }
    });
    mount({ threadId: undefined, onOpenThread });
    await waitFor(() => expect(screen.getByRole('button', { name: 'Create thread for selected recipe' })).toBeEnabled());
    fireEvent.change(screen.getByLabelText('Document IDs'), { target: { value: 'selected-primary' } });
    fireEvent.change(screen.getByLabelText('Run instruction'), { target: { value: 'Review this source' } });
    fireEvent.click(screen.getByRole('button', { name: 'Create thread for selected recipe' }));
    await waitFor(() => expect(onOpenThread).toHaveBeenCalledWith('actual-created-thread'));
    expect(submitted).toMatchObject({ recipe_id: graph.recipe.id, recipe_source: graph.recipe.source, document_ids: ['selected-primary'], intent: 'Review this source', branch: 'main' });
    expect(submitted).not.toHaveProperty('task');
    expect(fetch.mock.calls.filter(([input]) => (input as Request).method === 'POST')).toHaveLength(1);
  });
});

describe('pipeline mutation identity', () => {
  it('previews a verified supporting reference without adding it to primary document IDs or rewriting the recipe', async () => {
    const supporting = { ...document, document_id: 'context-letter', revision: 'verified-supporting-revision' };
    let command: Schema['RunRecipe'] | undefined;
    mockHttp(async request => {
      const path = new URL(request.url).pathname;
      if (path === '/api/corpus/records') return json({ items: [{ document_id: supporting.document_id, current: supporting, preview: 'Supporting text' }], next_after: null });
      if (path === '/api/corpus/documents') return json({ source: { revision: { document: supporting } } });
      if (path === '/api/runs/preview') { command = await request.json(); return json(prepared); }
      return undefined;
    });
    mount({ corpusId: 'letters' }); await design();
    fireEvent.click(screen.getByRole('button', { name: 'Choose supporting documents' }));
    fireEvent.click(await screen.findByRole('button', { name: 'context-letter' }));
    await screen.findByRole('button', { name: 'Remove supporting context-letter' });
    fireEvent.click(screen.getByRole('button', { name: 'Preview frozen inputs' }));
    await waitFor(() => expect(command).toBeDefined());
    expect(command?.document_ids).toEqual(['letter-7']);
    expect(command?.context_choice?.materials).toEqual({ supporting_1: supporting });
    expect(command?.recipe).toEqual(graph.recipe);
    fireEvent.click(screen.getByRole('button', { name: 'Remove supporting context-letter' }));
    expect(screen.getByRole('button', { name: 'Start exact preview' })).toBeDisabled();
  });
  it.each(['thread', 'recipe', 'branch', 'inputs'] as const)('ignores a late preview after changing %s', async change => {
    const pending = deferred<Response>();
    let command: unknown;
    mockHttp(async request => {
      if (new URL(request.url).pathname !== '/api/runs/preview') return undefined;
      command = await request.json(); return pending.promise;
    });
    const view = mount(); await design();
    fireEvent.click(screen.getByRole('button', { name: 'Preview frozen inputs' }));
    await waitFor(() => expect(command).toBeDefined());
    if (change === 'thread') { view.rerender({ threadId: 'two' }); await design(); }
    if (change === 'branch') { view.rerender({ branch: 'other' }); await design(); }
    if (change === 'recipe') fireEvent.change(screen.getByLabelText('Recipe starter'), { target: { value: JSON.stringify([secondGraph.recipe.source.repository, 'second']) } });
    if (change === 'inputs') fireEvent.change(screen.getByLabelText('Run instruction'), { target: { value: 'Changed instruction' } });
    await act(async () => { pending.resolve(json(prepared)); await pending.promise; });
    await waitFor(() => expect(screen.getByRole('button', { name: 'Start exact preview' })).toBeDisabled());
    expect(screen.queryByText(/Frozen preview/)).not.toBeInTheDocument();
    expect(command).toMatchObject({ thread_id: 'one', expected_revision: 7, recipe_source: graph.recipe.source, intent: 'Original instruction' });
  });

  it('rejects an old preview even when edited inputs return to their prior values', async () => {
    const pending = deferred<Response>();
    const requests: unknown[] = [];
    mockHttp(async request => {
      if (new URL(request.url).pathname !== '/api/runs/preview') return undefined;
      requests.push(await request.json()); return requests.length === 1 ? pending.promise : json({ ...prepared, input_sha256: '9'.repeat(64) });
    });
    mount(); await design();
    fireEvent.click(screen.getByRole('button', { name: 'Preview frozen inputs' }));
    await waitFor(() => expect(requests).toHaveLength(1));
    fireEvent.change(screen.getByLabelText('Run instruction'), { target: { value: 'Temporary correction' } });
    fireEvent.change(screen.getByLabelText('Run instruction'), { target: { value: 'Original instruction' } });
    await act(async () => { pending.resolve(json(prepared)); await pending.promise; });
    expect(screen.getByRole('button', { name: 'Start exact preview' })).toBeDisabled();
    fireEvent.click(screen.getByRole('button', { name: 'Preview frozen inputs' }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Start exact preview' })).toBeEnabled());
    expect(screen.getByText(/Frozen preview/)).toHaveTextContent('999999999999');
  });

  it('does not let stale validation overwrite a later authored edit', async () => {
    const pending = deferred<Response>();
    let validating = false;
    mockHttp(request => { if (request.method === 'POST' && new URL(request.url).pathname.endsWith('/validate')) { validating = true; return pending.promise; } });
    mount(); await design(); fireEvent.click(screen.getByRole('button', { name: 'Inspect revise' }));
    fireEvent.click(screen.getByRole('button', { name: 'Validate' }));
    await waitFor(() => expect(validating).toBe(true));
    fireEvent.change(screen.getByLabelText('Declared tools'), { target: { value: 'new_tool' } });
    await act(async () => { pending.resolve(json(graph)); await pending.promise; });
    expect(screen.getByLabelText('Declared tools')).toHaveValue('new_tool');
    expect(screen.getByText(/Authored changes are pending validation/)).toBeInTheDocument();
    expect(screen.queryByText(/Recipe is valid/)).not.toBeInTheDocument();
  });

  it('does not navigate to an old save after the save target changes', async () => {
    const pending = deferred<Response>();
    let saving: unknown;
    const fetch = mockHttp(async request => {
      if (request.method !== 'PUT') return undefined;
      saving = await request.json(); return pending.promise;
    });
    mount(); await design();
    fireEvent.change(screen.getByLabelText('Personal recipe ID'), { target: { value: 'first_copy' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save personal copy' }));
    await waitFor(() => expect(saving).toBeDefined());
    fireEvent.change(screen.getByLabelText('Personal recipe ID'), { target: { value: 'second_copy' } });
    await act(async () => { pending.resolve(json({ set_id: 'first_copy', path: 'prompts/personal/owner/first_copy.yaml', saved: true,
      source: { ...graph.recipe.source, scope: 'personal', owner_id: 'owner', commit_sha: '8'.repeat(40) }, blob_sha: '7'.repeat(40) })); await pending.promise; });
    expect(screen.getByLabelText('Personal recipe ID')).toHaveValue('second_copy');
    expect(saving).toEqual({ content: recipeContent({ ...graph.recipe, id: 'first_copy' }), expected_blob_sha: null });
    expect(screen.queryByText(/Personal recipe saved/)).not.toBeInTheDocument();
    expect(fetch.mock.calls.some(([input]) => (input instanceof Request ? input.url : String(input)).includes('/first_copy/graph'))).toBe(false);
  });

  it('keeps a late start receipt on its captured thread without changing the new pane selection', async () => {
    const pending = deferred<Response>();
    let started: unknown;
    mockHttp(async request => {
      const path = new URL(request.url).pathname;
      if (path === '/api/runs/preview') return json(prepared);
      if (path === '/api/runs' && request.method === 'POST') { started = await request.json(); return pending.promise; }
    });
    const view = mount(); await design();
    fireEvent.click(screen.getByRole('button', { name: 'Preview frozen inputs' }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Start exact preview' })).toBeEnabled());
    fireEvent.click(screen.getByRole('button', { name: 'Start exact preview' }));
    await waitFor(() => expect(started).toBeDefined());
    view.rerender({ threadId: 'two' }); await design();
    const receipt = { ...thread('one'), revision: 8, status: 'queued' };
    await act(async () => { pending.resolve(json(receipt)); await pending.promise; });
    expect(screen.getByRole('button', { name: 'Preview frozen inputs' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Start exact preview' })).toBeDisabled();
    expect(view.client.getQueryData(runKeys.status('owner', 'one'))).toEqual(receipt);
    expect(view.client.getQueryData(runKeys.status('owner', 'two'))).toEqual(thread('two'));
    expect(started).toMatchObject({ thread_id: 'one', expected_revision: 7, expected_prepared_sha256: prepared.input_sha256 });
  });

  it.each([false, true])('seeds Design from the exact historical recipe, selection and bound origins (recorded context: %s)', async reuseContext => {
    const commands: unknown[] = [];
    const requested: URL[] = [];
    mockHttp(async request => {
      const url = new URL(request.url); requested.push(url);
      if (url.pathname === '/api/runs/one') return json({ ...thread('one'), prepared: { type: 'prepared', run_id: 'new-run', input_sha256: 'new', payload_sha256: 'payload', closure_sha256: 'closure' } });
      if (url.pathname.endsWith('/nodes')) return json({ nodes: [], inputs: [], edges: [], run_id: 'old-run', recipe_sha256: graph.semantic_sha256, input_sha256: prepared.input_sha256, status: 'complete', reason: null, pending_step_id: null, selection: prepared.selection });
      if (url.pathname.endsWith('/recording')) return json({ prepared: { ...prepared, context_reference: reuseContext ? result : null }, checkpoints: [] });
      if (url.pathname === '/api/models/catalog') return json({ models: [{ provider: 'test', provider_model_id: 'recorded-model', input_name: 'recorded-model',
        display_name: 'Recorded model', connection_id: 'recorded-connection', connection_label: 'Recorded connection', selection: prepared.selection,
        is_available: true, supports_tools: false, context_window_tokens: null, max_output_tokens: null, capability_source: 'test' }],
        connection_status: {}, provider_status: {}, success: true, use_case: 'general', default_model: null, default_provider: null });
      if (url.pathname === '/api/runs/preview') { commands.push(await request.json()); return json(prepared); }
      if (url.pathname === '/api/runs' && request.method === 'POST') { commands.push(await request.json()); return json(thread('one')); }
    });
    mount({ runId: 'old-run' }); await design();
    await screen.findByRole('option', { name: 'Recorded model · Recorded connection' });
    fireEvent.click(screen.getByRole('button', { name: 'Preview frozen inputs' }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Start exact preview' })).toBeEnabled());
    fireEvent.click(screen.getByRole('button', { name: 'Start exact preview' }));
    await waitFor(() => expect(commands).toHaveLength(2));
    expect(requested.find(url => url.pathname.endsWith('/graph'))?.searchParams.get('commit_sha')).toBe(graph.recipe.source.commit_sha);
    expect(commands[0]).toMatchObject({ recipe: graph.recipe, recipe_source: graph.recipe.source,
      input_references: { 'external.prior': result }, document_ids: reuseContext ? [] : ['letter-7'], selection: prepared.selection, automation: prepared.automation, temperature: 0.2 });
    if (reuseContext) {
      expect(commands[0]).toMatchObject({ context_reference: result });
      expect(commands[0]).not.toHaveProperty('context_choice');
      expect(screen.queryByLabelText('Document IDs')).not.toBeInTheDocument();
    }
    expect(commands[1]).toMatchObject({ recipe_source: graph.recipe.source, input_references: { 'external.prior': result }, expected_prepared_sha256: prepared.input_sha256 });
  });

  it('requires an available selection when the recorded model is absent from the catalogue', async () => {
    const fetch = mockHttp(request => {
      const path = new URL(request.url).pathname;
      if (path.endsWith('/nodes')) return json({ nodes: [], inputs: [], edges: [], run_id: prepared.run_id,
        recipe_sha256: graph.semantic_sha256, input_sha256: prepared.input_sha256, status: 'complete', selection: prepared.selection });
      if (path.endsWith('/recording')) return json({ prepared, checkpoints: [] });
    });
    mount({ runId: prepared.run_id });
    await waitFor(() => expect(screen.getByRole('button', { name: 'Design' })).toBeEnabled());
    fireEvent.click(screen.getByRole('button', { name: 'Design' }));
    await screen.findByRole('option', { name: /recorded-model.*recorded; choose an available connection/ });
    expect(screen.getByRole('button', { name: 'Preview frozen inputs' })).toBeDisabled();
    expect(fetch.mock.calls.some(([input]) => (input instanceof Request ? input.url : String(input)).endsWith('/preview'))).toBe(false);
  });
});
