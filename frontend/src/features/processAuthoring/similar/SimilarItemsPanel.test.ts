import { createElement } from "react";
import type * as ReactModule from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import SimilarItemsPanel from "./SimilarItemsPanel";
import type { ProcessSearchItem } from "./processSearchApi";
import type { SimilarSearchState } from "./similarSearch";

const observed = vi.hoisted<{ state: SimilarSearchState }>(() => ({ state: { status: "loading" } }));
vi.mock("react", async (original) => {
  const react = await original<typeof ReactModule>();
  return { ...react, useState: (initial: unknown) => typeof initial === "object" && initial !== null && "status" in initial ? [observed.state, vi.fn()] : react.useState(initial) };
});
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../../errors/ErrorNotice", () => ({ default: () => createElement("p", { role: "alert" }, "search failed") }));
const item = (kind: ProcessSearchItem["kind"], itemId = kind): ProcessSearchItem => ({ kind, itemId, name: `Fictional ${kind}`, description: "A reusable definition", version: "a".repeat(40), reference: `${itemId}@${"a".repeat(40)}`, details: {}, score: 1 });
const render = (name: string, excludeItemId?: string) => renderToStaticMarkup(createElement(MemoryRouter, {}, createElement(SimilarItemsPanel, { projectId: "project", kind: "step", name, excludeItemId })));

beforeEach(() => { observed.state = { status: "loading" }; });
describe("similar items panel", () => {
  it("stays absent until text is entered", () => { expect(render(" ")).toBe(""); });
  it("shows loading, empty and failure states in the panel", () => {
    expect(render("letters")).toContain("authoring.similar.loading");
    observed.state = { status: "loaded", value: [] };
    expect(render("letters")).toContain("authoring.similar.empty");
    observed.state = { status: "failed", error: { kind: "serverUnreachable" } };
    expect(render("letters")).toContain('role="alert"');
  });
  it("opens exact versions, offers workflow reuse only for steps/workflows and omits the edited item", () => {
    observed.state = { status: "loaded", value: [item("step"), item("workflow"), item("artifact"), item("skill"), item("label_list")] };
    const html = render("letters", "skill");
    expect(html).toContain(`/items/step@${"a".repeat(40)}`);
    expect(html).toContain(`/workflows/workflow@${"a".repeat(40)}`);
    expect(html.match(/authoring.similar.use/g)).toHaveLength(2);
    expect(html).not.toContain("Fictional skill");
    expect(html).toContain("A reusable definition");
  });
});
