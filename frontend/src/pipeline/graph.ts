import type { Edge, Node, XYPosition } from '@xyflow/react';
import type { components } from '../threads/api.generated';

export type Schema = components['schemas'];
export type Recipe = Schema['Recipe'];
export type RecipeGraph = Schema['RecipeGraph'];
export type GraphNode = RecipeGraph['nodes'][number];
export type RunNodes = Schema['RunNodes'];
export type OpenReference = Schema['ArtifactRef'] | Schema['DocumentRef'];
export type CanvasNode = Node<{
  definition: GraphNode | Schema['RunNode'] | Schema['RunInputNode'];
  status: string;
  label: string;
  mode?: Schema['RunNode']['mode'];
  ports: string[];
  reference?: OpenReference;
  actor?: string;
}, 'pipeline'>;

function reference(node: CanvasNode['data']['definition']): OpenReference | undefined {
  if (!('config' in node)) return 'output_type' in node ? node.output ?? undefined : undefined;
  if (node.config.kind === 'saved_result') return node.config.reference ?? undefined;
  if (node.config.kind === 'material') return node.config.document;
  if (node.config.kind === 'sources' && node.config.documents?.length === 1) return node.config.documents[0];
  return undefined;
}

export function canvasGraph(
  graph: RecipeGraph | RunNodes,
  layout?: Schema['RecipeLayout'],
): { nodes: CanvasNode[]; edges: Edge[] } {
  const definitions = 'recipe' in graph ? graph.nodes : [...graph.inputs, ...graph.nodes];
  const edges = graph.edges;
  let inputOrdinal = 0;
  let functionOrdinal = 0;
  const nodes: CanvasNode[] = definitions.map(definition => {
    const input = 'config' in definition;
    const ordinal = input ? inputOrdinal++ : functionOrdinal++;
    const run = !('recipe' in graph);
    return {
      id: definition.id,
      type: 'pipeline',
      position: layout?.positions?.[definition.id] ?? { x: input ? 0 : 380, y: ordinal * 155 },
      data: {
        definition,
        label: input ? `${definition.config.kind}: ${definition.id}` : `${definition.kind}: ${definition.id}`,
        status: run ? ('status' in definition ? definition.status ?? 'frozen' : 'frozen') : input ? 'configured' : 'authored',
        mode: input ? undefined : definition.mode,
        ports: Array.from(new Set([
          ...('needs' in definition ? Object.keys(definition.inputs) : []),
          ...edges.filter(edge => edge.consumer === definition.id).map(edge => edge.port),
        ])),
        reference: reference(definition),
        actor: 'actor_id' in definition ? definition.actor_id ?? definition.awaiting_actor_id ?? undefined : undefined,
      },
    };
  });
  return { nodes, edges: edges.map((edge, ordinal) => ({
    id: `${edge.producer}:${edge.consumer}:${edge.port}:${edge.selection ?? ''}:${ordinal}`,
    source: edge.producer, target: edge.consumer, sourceHandle: 'output', targetHandle: edge.port,
    label: `${edge.port}${edge.selection ? `.${edge.selection}` : ''} : ${edge.result_type}`,
    type: 'smoothstep',
    style: { strokeDasharray: (edge.edge_type ?? 'result') === 'result' ? undefined : '5 4' },
    data: { declaration: edge },
  })) };
}

/** Layout is persisted independently; it contains no recipe or output revisions. */
export function movedLayout(layout: Schema['RecipeLayout'], id: string, position: XYPosition): Schema['RecipeLayout'] {
  return { ...layout, positions: { ...layout.positions, [id]: { x: position.x, y: position.y } } };
}

/** JSON is valid YAML; source is supplied by the backend's pinned loader. */
export function recipeContent(recipe: Recipe): string {
  const { source: _source, ...authored } = recipe;
  void _source;
  return JSON.stringify({ schema_version: 3, ...authored }, null, 2);
}

export function replaceStep(recipe: Recipe, step: Schema['RecipeStep']): Recipe {
  return { ...recipe, steps: recipe.steps.map(current => current.id === step.id ? step : current) };
}

export function bindPort(recipe: Recipe, stepId: string, port: string, producer: string): Recipe {
  const step = recipe.steps.find(current => current.id === stepId);
  if (!step) return recipe;
  const inputs = { ...step.inputs };
  if (producer) inputs[port] = producer;
  else delete inputs[port];
  return replaceStep(recipe, { ...step, inputs });
}

export function compatibleProducers(graph: RecipeGraph, consumer: Pick<Schema['GraphNode'], 'id' | 'ordinal'>, port: Schema['GraphPort']): GraphNode[] {
  return graph.nodes.filter(node => node.id !== consumer.id &&
    (node.node_type === 'input' ? node.config.kind === 'saved_result' : node.ordinal < consumer.ordinal) &&
    (port.types.includes('*') || port.types.includes(node.output)));
}
