import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeEach, expect, it } from "vitest";
import i18n from "../../../i18n";
import { EX, termUsedFinding } from "../state/reviewFixtures";
import ConflictRowView from "./ConflictRowView";
import type { ConflictRow } from "./conflictRows";

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

const finding = termUsedFinding("example", "conflict");
const reliesOn = (terms: readonly { iri: string; renamedTo: string | null }[]): ConflictRow =>
  ({
    kind: "item_relies_on",
    level: "conflict",
    item: finding.item,
    terms,
    changeKinds: ["removed"],
    via: [],
  }) as unknown as ConflictRow;
const text = (row: ConflictRow, labels: Readonly<Record<string, string>>) =>
  renderToStaticMarkup(
    withWorkspace(
      createElement(
        MemoryRouter,
        null,
        createElement(ConflictRowView, {
          row,
          labels,
          changedItemIds: new Set<string>(),
          onFocusItem: () => undefined,
        }),
      ),
    ),
  )
    .replace(/<[^>]+>/gu, " ")
    .replace(/\s+/gu, " ");

// Spec: usability round 4 (P1, P-F, his "raw iris") and the orchestrator's 4 Nov list (ConflictRowView.tsx:112): a
// conflict row names a term as the outline does, by its label; with none anywhere, the review's fallback, never the
// end of its IRI.
it("names the terms an item relies on by their labels, renamed ones too", () => {
  const markup = text(reliesOn([{ iri: `${EX}trigger_bearer`, renamedTo: `${EX}bearer_trigger` }]), {
    [`${EX}trigger_bearer`]: "Holder trigger",
    [`${EX}bearer_trigger`]: "Trigger of the holder",
  });
  expect(markup).toContain("Holder trigger");
  expect(markup).toContain("Trigger of the holder");
  expect(markup).not.toContain("trigger_bearer");
  expect(markup).not.toContain("bearer_trigger");
});

it("says a term has no label rather than showing its IRI's end", () => {
  const markup = text(reliesOn([{ iri: `${EX}trigger_bearer`, renamedTo: null }]), {});
  expect(markup).toContain(i18n.t("reviews.unnamedTerm"));
  expect(markup).not.toContain("trigger_bearer");
});
