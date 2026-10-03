import { expect, test, vi } from "vitest";
import { collectAncestorIris } from "./hierarchyPaths";

test("shared ancestry is visited once while every parent path is retained", () => {
  const graph = new Map([
    ["leaf", { parents: ["left", "right"] }],
    ["other", { parents: ["right"] }],
    ["left", { parents: ["root"] }],
    ["right", { parents: ["root"] }],
    ["root", { parents: [] }],
  ]);
  const read = vi.spyOn(graph, "get");

  expect(collectAncestorIris(["leaf", "other"], graph)).toEqual(
    new Set(["left", "right", "root"])
  );
  expect(read.mock.calls.filter(([iri]) => iri === "root")).toHaveLength(1);
});

test("cycles and absent referenced parents terminate without losing reachable ancestors", () => {
  const graph = new Map([
    ["a", { parents: ["b"] }],
    ["b", { parents: ["a", "missing"] }],
  ]);

  expect(collectAncestorIris(["a"], graph)).toEqual(new Set(["a", "b", "missing"]));
  expect(collectAncestorIris(["absent"], graph)).toEqual(new Set());
});

test("deep hierarchies do not depend on the JavaScript call stack", () => {
  const graph = new Map<string, { parents: string[] }>();
  for (let index = 0; index < 15000; index += 1) {
    graph.set(String(index), { parents: index ? [String(index - 1)] : [] });
  }

  const ancestors = collectAncestorIris(["14999"], graph);
  expect(ancestors.size).toBe(14999);
  expect(ancestors.has("0")).toBe(true);
});
