import { bindPort, canvasGraph, compatibleProducers, movedLayout, recipeContent } from "./graph";
import { graph, node, result } from "./fixtures.testSupport";

test("preserves backend input nodes, typed edges and exact references", () => {
  const view = canvasGraph(graph);
  expect(view.nodes.map(value => value.id)).toEqual(graph.nodes.map(value => value.id));
  expect(view.nodes[0].data.reference).toBe(result);
  expect(view.edges[0]).toMatchObject({ source: "external.prior", target: "review", targetHandle: "target" });
  expect(view.edges[1].style?.strokeDasharray).toBe("5 4");
  expect(view.edges[0].data?.declaration).toBe(graph.edges[0]);
});

test("schema3 authorship and layout stay separate", () => {
  const content = recipeContent(graph.recipe);
  expect(JSON.parse(content)).toMatchObject({ schema_version: 3, steps: graph.recipe.steps });
  expect(JSON.parse(content)).not.toHaveProperty("source");
  expect(JSON.parse(content)).not.toHaveProperty("stages");
  const layout = movedLayout({ positions: {} }, "review", { x: 10, y: 20 });
  expect(layout.positions?.review).toEqual({ x: 10, y: 20 });
  expect(recipeContent(graph.recipe)).toBe(content);
});

test("only preceding compatible results bind; context edges cannot become result bindings", () => {
  expect(compatibleProducers(graph, { id: "review", ordinal: 0 }, { types: ["model"], required: true }).map(value => value.id)).toEqual(["external.prior"]);
  expect(bindPort(graph.recipe, "review", "target", "").steps[0].inputs).toEqual({});
  expect(graph.recipe.steps[0].inputs).toEqual({ target: "external.prior" });
});

test("run status comes from recorded nodes and never invents acceptance", () => {
  const view = canvasGraph({ run_id: "demo-attempt", input_sha256: "e".repeat(64), recipe_sha256: "d".repeat(64), status: "paused",
    reason: null, pending_step_id: "review", selection: null, nodes: [node], inputs: [], edges: [] });
  expect(view.nodes[0].data.status).toBe("needs_input");
  expect(view.nodes[0].data.actor).toBe("demo-owner");
});
