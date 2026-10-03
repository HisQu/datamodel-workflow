import { describe, expect, it } from 'vitest';
import { bindPort, canvasGraph, compatibleProducers, movedLayout, recipeContent, type RunNodes } from './graph';
import { document, graph, progress, result } from './fixtures';

describe('canonical pipeline canvas adapter', () => {
  it('preserves all inputs, exact result references, typed ports and backend edges', () => {
    const view = canvasGraph(graph);
    expect(view.nodes.map(node => node.id)).toEqual(graph.nodes.map(node => node.id));
    expect(view.nodes[0].data.reference).toBe(result);
    expect(view.nodes[1].data.reference).toBe(document);
    expect(view.edges[0].data?.declaration).toBe(graph.edges[0]);
    expect(view.edges[0]).toMatchObject({ source: 'external.prior', target: 'revise', targetHandle: 'target' });
    expect(view.edges[1].style?.strokeDasharray).toBe('5 4');
    expect(view.nodes[2].data.mode).toBe('human');
    expect(view.nodes[2].data.status).toBe('authored');
  });
  it('moves inputs using layout only, preserving recipe content and semantic identity', () => {
    const content = recipeContent(graph.recipe);
    const layout = { positions: { revise: { x: 100, y: 40 } } };
    const moved = movedLayout(layout, 'external.prior', { x: 23, y: 75 });
    expect(layout.positions).toEqual({ revise: { x: 100, y: 40 } });
    expect(canvasGraph(graph, moved).nodes[0].position).toEqual({ x: 23, y: 75 });
    expect(recipeContent(graph.recipe)).toBe(content);
    expect(graph.semantic_sha256).toBe('d'.repeat(64));
    expect(JSON.parse(content)).toMatchObject({ schema_version: 3, steps: graph.recipe.steps });
    expect(JSON.parse(content)).not.toHaveProperty('source');
    expect(moved).not.toHaveProperty('recipe');
  });
  it('renders historical frozen inputs and actual completion without claiming acceptance', () => {
    const frozen: RunNodes = { run_id: 'old-run', input_sha256: 'e'.repeat(64), recipe_sha256: 'f'.repeat(64), status: 'complete',
      reason: null, pending_step_id: null, selection: null, nodes: [progress],
      inputs: [{ id: 'external.prior', output: 'model', config: { kind: 'saved_result', alias: 'prior', declared_type: 'model', reference: result } }], edges: graph.edges.slice(0, 1) };
    const view = canvasGraph(frozen);
    expect(view.nodes.map(node => node.id)).toEqual(['external.prior', 'revise']);
    expect(view.nodes[0].data.status).toBe('frozen');
    expect(view.nodes[1].data.status).toBe('completed');
    expect(view.nodes[1].data.reference).toBe(result);
    expect(view.nodes[1].data.actor).toBe('reviewer');
    expect(view.edges[0].data?.declaration).toBe(frozen.edges[0]);
    expect(view.nodes.some(node => node.data.status === 'accepted')).toBe(false);
  });
  it('binds only compatible exact producers without mutating the authored recipe', () => {
    const consumer = graph.nodes.find(node => node.node_type === 'function');
    if (!consumer || consumer.node_type !== 'function') throw new Error('Missing fixture function');
    expect(compatibleProducers(graph, consumer, consumer.inputs.target).map(node => node.id)).toEqual(['external.prior']);
    const unbound = bindPort(graph.recipe, 'revise', 'target', '');
    expect(unbound.steps[0].inputs).toEqual({});
    expect(graph.recipe.steps[0].inputs).toEqual({ target: 'external.prior' });
  });
});
