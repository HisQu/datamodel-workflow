import type { RecipeGraph, Schema } from './graph';

const source: Schema['PromptSource'] = { repository: 'team/prompts', commit_sha: 'a'.repeat(40), path: 'recipes/design.yaml', scope: 'default' };
export const document: Schema['DocumentRef'] = { project_id: 'p', corpus_id: 'letters', document_id: 'letter-7', revision: 'exact-revision', text_sha256: 'b'.repeat(64) };
export const result: Schema['ArtifactRef'] = { producer_id: 'prior:model', kind: 'model', sha256: 'c'.repeat(64),
  origin: { thread_id: 'prior', attempt_id: 'attempt', item_id: 'item', stage_id: 'model', sha256: 'c'.repeat(64) } };
export const graph: RecipeGraph = {
  semantic_sha256: 'd'.repeat(64), external_inputs: { prior: 'model' },
  recipe: { id: 'design', source, external_inputs: { prior: 'model' }, steps: [{ id: 'revise', kind: 'edit', inputs: { target: 'external.prior' } }] },
  nodes: [
    { node_type: 'input', id: 'external.prior', output: 'model', config: { kind: 'saved_result', alias: 'prior', declared_type: 'model', reference: result }, recipe_path: '/external_inputs/prior' },
    { node_type: 'input', id: 'context.sources', output: 'sources', config: { kind: 'sources', documents: [document] } },
    { node_type: 'function', id: 'revise', ordinal: 0, kind: 'edit', mode: 'human', output: 'model', needs: [], inputs: { target: { types: ['model'], required: true } } },
  ],
  edges: [{ producer: 'external.prior', consumer: 'revise', port: 'target', result_type: 'model', edge_type: 'result' },
    { producer: 'context.sources', consumer: 'revise', port: 'sources', result_type: 'sources', edge_type: 'context' }],
};

export const progress: Schema['RunNode'] = { id: 'revise', ordinal: 0, kind: 'edit', mode: 'human', automatic_when_valid: false,
  output_type: 'model', status: 'completed', output: result, actor_id: 'reviewer', actor_mode: 'person', calls: [], software: null,
  action: null, awaiting_actor_id: null, report: { valid: true }, check_evidence: null, created_at: null, reason: null };
