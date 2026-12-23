// Spec: #289 and #283 (18 Dec: a pre-check off the server found in a minute what the import Run found only at its
// merge). Before anyone starts the import, the data model page says what it would do: each module's release before and
// after, the terms it removes by their names, each item that still names one with its new name where renamed, and the
// document view terms its merge would refuse; or that nothing breaks; or that the version is there already. No ID is
// shown. Fictional data.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeEach, expect, it } from "vitest";
import type { UpstreamPreview } from "../../../api/content/upstreamPreviewApi";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import UpstreamPreviewResult from "./UpstreamPreviewResult";

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

const CORE = "https://example.invalid/fictional/core#";
const SKILL_ID = "019a0000-0000-7000-8000-000000000289";

const preview: UpstreamPreview = {
  current: false,
  commit: "c".repeat(40),
  moduleUpdates: [
    {
      module: "core-id",
      name: "Fictional core",
      itemVersion: null,
      repository: "https://example.invalid/fictional/ontology",
      oldRef: "main",
      ref: "main",
      oldCommit: "a".repeat(40),
      newCommit: "c".repeat(40),
      oldRelease: "0.12.1",
      newRelease: "0.13.0",
      oldLicence: null,
      licence: null,
    },
  ],
  termChanges: [
    { iri: `${CORE}attests`, kinds: ["removed"], labels: [{ text: "attests entity", language: "en" }] },
    { iri: `${CORE}Proxy`, kinds: ["removed", "renamed"], labels: [{ text: "Entity proxy", language: "en" }] },
    { iri: `${CORE}Chapter`, kinds: ["added"], labels: [] },
  ],
  broken: [
    {
      item: { kind: "skill", itemId: SKILL_ID, name: "Extracting an entry", reference: `${SKILL_ID}@b289` },
      terms: [`${CORE}attests`, `${CORE}Proxy`],
      renamedTo: [null, `${CORE}Attestation`],
    },
  ],
  otherUses: 3,
  documentView: [{ field: "abox_view.mention_path.1", term: `${CORE}attests`, role: "property" }],
};

const render = (shown: UpstreamPreview) =>
  renderToStaticMarkup(
    withWorkspace(createElement(MemoryRouter, null, createElement(UpstreamPreviewResult, { preview: shown }))),
  );

it("says what the import would change, what it breaks and what its merge would refuse, before it starts", () => {
  const markup = render(preview);
  expect(markup).toContain("What this import would do");
  expect(markup).toContain("Fictional core</span>: 0.12.1 →");
  expect(markup).toContain("0.13.0");
  expect(markup).toContain("Removes: attests entity, Entity proxy");
  expect(markup).toContain("Extracting an entry");
  expect(markup).toContain("attests entity, Entity proxy (now Attestation)");
  expect(markup).toContain("Its merge would refuse the document view");
  expect(markup).toContain("the property attests entity in");
  expect(markup).toContain("3 more items use a term whose meaning changes");
  expect(markup.replace(/<[^>]+>/g, "")).not.toContain(SKILL_ID);
  expect(markup).not.toContain("Nothing in the project names a term it removes.");
});

it("says when nothing breaks, and when the modules have the version already", () => {
  expect(render({ ...preview, broken: [], documentView: [], otherUses: 0 })).toContain(
    "Nothing in the project names a term it removes.",
  );
  expect(render({ current: true })).toContain("there is nothing to import");
});
