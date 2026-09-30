import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import WorkflowOverview from "./WorkflowOverview";
import { RecipeSet, RecipeStageType } from "../../threads/recipes";

const mockFitView = jest.fn().mockResolvedValue(true);
let mockNodeCount = 0;

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("@xyflow/react", () => {
  const React = require("react");
  return { Background: () => null, Position: { Right: "right", Left: "left" },
    MarkerType: { ArrowClosed: "arrowclosed" },
    ReactFlow: ({ nodes, edges, defaultEdgeOptions, onNodeClick, onNodesChange, onInit, children }: any) => {
      mockNodeCount = nodes.length;
      onInit({ fitView: mockFitView });
      return React.createElement("div", {},
      nodes.map((node: any) => React.createElement("button", { key: node.id,
        onClick: () => onNodeClick(null, node),
        onKeyDown: (event: any) => { if (event.key === "Enter") onNodesChange([{ type: "select", id: node.id, selected: true }]); } }, node.id)),
      React.createElement("output", { "data-testid": "connections" },
        edges.map((edge: any) => `${edge.source}->${edge.target}:${edge.label}`).join(",")),
      React.createElement("output", { "data-testid": "geometry" },
        `${nodes.map((node: any) => `${node.targetPosition}/${node.sourcePosition}`).join(",")};` +
        `${defaultEdgeOptions.type}/${defaultEdgeOptions.markerEnd.type}`), children);
    } };
});

test("adding a stage fits the enlarged graph once without refitting on selection or rename", () => {
  const animationFrame = jest.spyOn(window, "requestAnimationFrame").mockImplementation(callback => {
    callback(0);
    return 1;
  });
  mockFitView.mockClear();
  const plan = { id: "plan", parser: "plan" as const, validator: "plan" as const,
    inputs: {}, messages: [] };
  const model = { id: "model", parser: "model" as const, validator: "model" as const,
    inputs: { plan: "plan" }, messages: [] };
  const recipe: RecipeSet = { schema_version: 2, id: "work", stages: [plan, model] };
  const view = render(<WorkflowOverview recipe={recipe} selectedId="plan" onSelect={jest.fn()} />);
  expect(mockFitView).not.toHaveBeenCalled();
  const withCq: RecipeSet = { ...recipe, stages: [
    { id: "cq_2", parser: "cq", validator: "cq", inputs: {}, messages: [] }, plan, model,
  ] };
  view.rerender(<WorkflowOverview recipe={withCq} selectedId="plan" onSelect={jest.fn()} />);
  expect(mockFitView).toHaveBeenCalledTimes(1);
  expect(mockFitView).toHaveBeenCalledWith({ padding: 0.2, duration: 0 });
  view.rerender(<WorkflowOverview recipe={withCq} selectedId="model" onSelect={jest.fn()} />);
  view.rerender(<WorkflowOverview recipe={{ ...withCq, stages: [
    { ...withCq.stages[0], id: "cq_renamed" }, plan, model,
  ] }} selectedId="cq_renamed" onSelect={jest.fn()} />);
  expect(mockFitView).toHaveBeenCalledTimes(1);
  animationFrame.mockRestore();
});

test("overview selects a step and draws only its executable input bindings", () => {
  const recipe: RecipeSet = { schema_version: 2, id: "work", stages: [
    { id: "annotate", parser: "annotation", validator: "annotation", inputs: {}, messages: [] },
    { id: "plan", parser: "plan", validator: "plan", inputs: { annotations: "annotate" }, messages: [] },
    { id: "model", parser: "model", validator: "model", inputs: { plan: "plan" }, messages: [] },
  ] };
  const onSelect = jest.fn();
  render(<WorkflowOverview recipe={recipe} selectedId="plan" onSelect={onSelect} />);
  expect(screen.getByTestId("connections").textContent)
    .toBe("annotate->plan:threads.recipePort.annotations,plan->model:threads.recipePort.plan");
  expect(screen.getByTestId("geometry").textContent)
    .toBe("left/right,left/right,left/right;straight/arrowclosed");
  fireEvent.click(screen.getByRole("button", { name: "model" }));
  expect(onSelect).toHaveBeenCalledWith("model");
});

test("catalogued external input appears as one source node and refits when bound", () => {
  const animationFrame = jest.spyOn(window, "requestAnimationFrame").mockImplementation(callback => {
    callback(0); return 1;
  });
  const types: RecipeStageType[] = [{ type: "plan", output: "plan", tools: [], inputs: [
    { name: "cqs", accepts: "cqs", required: false,
      external_sources: [{ id: "prepared.cqs", label: "Selected CQ decision" }] },
  ] }];
  const plan = { id: "plan", parser: "plan" as const, validator: "plan" as const, inputs: {}, messages: [] };
  const model = { id: "model", parser: "model" as const, validator: "model" as const,
    inputs: { plan: "plan" }, messages: [] };
  const recipe: RecipeSet = { schema_version: 2, id: "work", stages: [plan, model] };
  const onSelect = jest.fn();
  mockFitView.mockClear();
  const view = render(<WorkflowOverview recipe={recipe} types={types} selectedId="plan" onSelect={onSelect} />);
  view.rerender(<WorkflowOverview recipe={{ ...recipe, stages: [
    { ...plan, inputs: { cqs: "prepared.cqs" } }, model,
  ] }} types={types} selectedId="plan" onSelect={onSelect} />);
  expect(mockNodeCount).toBe(3);
  expect(screen.getByTestId("connections").textContent).toContain("prepared.cqs->plan:threads.recipePort.cqs");
  expect(mockFitView).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole("button", { name: "prepared.cqs" }));
  expect(onSelect).not.toHaveBeenCalled();
  animationFrame.mockRestore();
});


test("keyboard node selection opens the same stage and ignores external sources", () => {
  const recipe: RecipeSet = { schema_version: 2, id: "work", external_inputs: { prior: "plan" }, stages: [
    { id: "plan", parser: "plan", validator: "plan", messages: [] },
    { id: "model", parser: "model", validator: "model", inputs: { plan: "external.prior" }, messages: [] },
  ] };
  const onSelect = jest.fn();
  render(<WorkflowOverview recipe={recipe} selectedId="plan" onSelect={onSelect} />);
  fireEvent.keyDown(screen.getByRole("button", { name: "model" }), { key: "Enter" });
  expect(onSelect).toHaveBeenCalledWith("model");
  onSelect.mockClear();
  fireEvent.keyDown(screen.getByRole("button", { name: "external.prior" }), { key: "Enter" });
  expect(onSelect).not.toHaveBeenCalled();
});
