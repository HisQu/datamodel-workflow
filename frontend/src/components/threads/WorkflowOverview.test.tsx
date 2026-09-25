import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import WorkflowOverview from "./WorkflowOverview";
import { RecipeSet } from "../../threads/recipes";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("@xyflow/react", () => {
  const React = require("react");
  return { Background: () => null, Position: { Right: "right", Left: "left" },
    MarkerType: { ArrowClosed: "arrowclosed" }, ReactFlow: ({ nodes, edges, defaultEdgeOptions, onNodeClick }: any) =>
    React.createElement("div", {},
      nodes.map((node: any) => React.createElement("button", { key: node.id,
        onClick: () => onNodeClick(null, node) }, node.id)),
      React.createElement("output", { "data-testid": "connections" },
        edges.map((edge: any) => `${edge.source}->${edge.target}:${edge.label}`).join(",")),
      React.createElement("output", { "data-testid": "geometry" },
        `${nodes.map((node: any) => `${node.targetPosition}/${node.sourcePosition}`).join(",")};` +
        `${defaultEdgeOptions.type}/${defaultEdgeOptions.markerEnd.type}`)) };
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
