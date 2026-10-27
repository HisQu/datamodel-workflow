import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { ANNOTATE_AND_MODEL, denseWorkflow, fixtureCatalogue, fixtureWorkflow } from "../model/processFixtures";
import { workflowGraph } from "../model/workflowGraph";
import { EDGE_KIND_ORDER, EDGE_KINDS, edgeClassName } from "./edgeKinds";

/** A locale's texts by dotted key, as i18next reads `workflows.json`. */
function texts(language: string): ReadonlyMap<string, unknown> {
  const flat = new Map<string, unknown>();
  const walk = (value: unknown, prefix: string) => {
    if (value !== null && typeof value === "object") {
      for (const [key, child] of Object.entries(value)) walk(child, `${prefix}.${key}`);
    } else {
      flat.set(prefix, value);
    }
  };
  walk(JSON.parse(readFileSync(new URL(`../../../i18n/locales/${language}/workflows.json`, import.meta.url), "utf8")), "workflows");
  return flat;
}

describe("edge kinds", () => {
  it("name every kind of edge the graph draws in the legend, with its meaning, in English and German", () => {
    const drawn = new Set([...workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), fixtureCatalogue(), new Set()).edges, ...workflowGraph(denseWorkflow(4), fixtureCatalogue(), new Set()).edges].map((edge) => edge.kind));
    expect([...drawn].every((kind) => EDGE_KIND_ORDER.includes(kind))).toBe(true);
    expect([...EDGE_KIND_ORDER].sort()).toEqual(Object.keys(EDGE_KINDS).sort());
    for (const language of ["en", "de"]) {
      const locale = texts(language);
      for (const sample of [...EDGE_KIND_ORDER.map((kind) => EDGE_KINDS[kind].sample), "waitsForRun"]) {
        for (const key of [`workflows.legend.samples.${sample}`, `workflows.legend.meanings.${sample}`]) {
          expect(typeof locale.get(key), `${language} ${key}`).toBe("string");
        }
      }
    }
  });

  it("dots only a then into a step that runs on request", () => {
    expect(edgeClassName("then", true)).toContain("app-flow-edge-optional");
    expect(edgeClassName("step_result", true)).not.toContain("app-flow-edge-optional");
    expect(edgeClassName("read", false)).toBe("app-flow-edge app-flow-edge-read");
  });
});
