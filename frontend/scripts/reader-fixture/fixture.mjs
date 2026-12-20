/* global document, window */
// The reader fixture's page (render.mjs builds it): DMW's real reader on a recorded worked example, with the API's
// answers served from the exported files and the project's real view item from its seed. Options come from
// `window.READER_FIXTURE`: { language, theme, entities, view, statements } (statements: the first N only).
import { createElement, StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import example from "reader-fixture-example";
import viewItem from "reader-fixture-view";
import i18n from "../../src/i18n";
import "../../src/index.css";
import { ProjectContext } from "../../src/projects/projectContext";
import { WorkspaceContext } from "../../src/shell/workspace/workspaceContext";
import TextWithStatements from "../../src/features/sources/document/regest/TextWithStatements";

const options = { language: "de", theme: "light", entities: false, view: true, ...window.READER_FIXTURE };
const PROJECT = "fixture";
const json = (status, body) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

window.fetch = (input) => {
  const path = new URL(typeof input === "string" ? input : input.url, window.location.href).pathname;
  if (path.endsWith("/content/roles/abox_view")) {
    return Promise.resolve(
      options.view
        ? json(200, {
            reference: "abox-view@fixture",
            kind: "artifact",
            name: "abox-view",
            description: null,
            rdf: null,
            definition: viewItem,
          })
        : json(404, { status: 404, code: "resource_not_found", details: { resource_kind: "role" } }),
    );
  }
  if (path.endsWith("/content/ontology/terms"))
    return Promise.resolve(json(200, { version: "fixture@c", modules: [], namespaces: [], terms: example.terms }));
  console.warn(`reader fixture: no answer for ${path}`);
  return Promise.resolve(json(404, { status: 404, code: "resource_not_found", details: {} }));
};

const noop = () => {};
const projects = {
  projects: { status: "loaded", value: [] },
  selectedProjectId: PROJECT,
  selectedProject: null,
  mayChoose: () => true,
  reloadProjects: noop,
  refreshSelectedProject: noop,
};
const workspace = {
  contentPlacement: "active",
  tab: "fixture",
  isActive: true,
  open: noop,
  addressOf: (route) => route,
  close: noop,
  setTitle: noop,
  confirmLeave: (then) => {
    then();
  },
  back: noop,
};
const fullText = example.texts.join("\n");
// The parts' paths as DMW's corpus import names an entry's lines (`input_segments.py`): its head, then subentry.n.
const paths = example.texts.map((_, index) => (index === 0 ? "head" : `subentry.${String(index)}`));
const document_ = {
  ref: { documentId: "doc", version: "v" },
  fullText,
  metadata: {},
  segments: example.texts.map((text, index) => ({
    segmentPath: paths[index],
    segmentType: index === 0 ? "head" : "subentry",
    start: example.offsets[index],
    end: example.offsets[index] + text.length,
    text,
  })),
};
const onPath = (statement) => ({
  ...statement,
  evidence: statement.evidence.map((span) => ({
    ...span,
    segment: span.segment.replace(/#(\d+)$/, (_, index) => `#${paths[Number(index)]}`),
  })),
});
const statements = (
  options.statements === undefined ? example.statements : example.statements.slice(0, options.statements)
).map(onPath);
const results = [{ source: "fixture", model: `fixture@${"a".repeat(40)}`, accepted: true, statements }];

document.documentElement.setAttribute("data-theme", options.theme);
await i18n.changeLanguage(options.language);
const root = createRoot(document.getElementById("root"));
const reader = {
  document: document_,
  project: PROJECT,
  results,
  annotations: null,
  askInProject: undefined,
  askWith: null,
};
// Rendered again with the same data, as a Run's live update renders the page above it (measure.mjs).
window.renderReader = () => {
  root.render(
    createElement(
      StrictMode,
      null,
      createElement(
        MemoryRouter,
        null,
        createElement(
          ProjectContext.Provider,
          { value: projects },
          createElement(WorkspaceContext.Provider, { value: workspace }, createElement(TextWithStatements, reader)),
        ),
      ),
    ),
  );
};
window.renderReader();

// With entities on, the reader's own switch is clicked once it is there, as a person would.
if (options.entities) {
  const started = Date.now();
  const click = () => {
    const box = document.querySelector("input[type=checkbox]");
    if (box !== null) box.click();
    else if (Date.now() - started < 5000) window.setTimeout(click, 50);
  };
  click();
}
