import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import type { ModuleUpdate, Review, UpstreamChange } from "../../../api/content/reviewDecoders";
import i18n from "../../../i18n";
import { fictionalReview } from "../state/reviewFixtures";
import ReviewFirstLines from "./ReviewFirstLines";

// What depends on the modules is ChangeDependents' own test's; it needs the workspace.
vi.mock("./ChangeDependents", () => ({ default: () => null }));

const MODULE = "019a0000-0000-7000-8000-000000000001";

function shown(review: Review): string {
  return renderToStaticMarkup(
    createElement(MemoryRouter, null, createElement(ReviewFirstLines, { review, onChanged: () => undefined })),
  );
}

function imported(oldLicence: string | null, licence: string | null): ModuleUpdate {
  return {
    module: MODULE,
    name: "Fictional core 0.2.0",
    itemVersion: null,
    repository: "https://example.invalid/fictional/ontology",
    oldRef: "main",
    ref: "main",
    oldCommit: "a".repeat(40),
    newCommit: "b".repeat(40),
    oldRelease: "0.1.0",
    newRelease: "0.2.0",
    oldLicence,
    licence,
  };
}

function changed(overrides: Partial<UpstreamChange> = {}): UpstreamChange {
  return {
    module: MODULE,
    name: "Fictional core 0.2.0",
    licence: "CC BY-NC-ND 4.0",
    shareable: false,
    permission: null,
    ...overrides,
  };
}

// Spec: the import-licence contract of 9 Dec (PRV-143): a licence the new files declare otherwise shows
// before the merge; an unchanged one says nothing.
it("shows an import's changed licence beside its release, and nothing for an unchanged one", async () => {
  await i18n.changeLanguage("en");

  expect(shown(fictionalReview({ moduleUpdates: [imported("CC BY 4.0", "CC BY-NC-ND 4.0")] }))).toContain(
    "licence CC BY 4.0 → CC BY-NC-ND 4.0",
  );
  expect(shown(fictionalReview({ moduleUpdates: [imported("CC BY 4.0", "CC BY 4.0")] }))).not.toContain("licence");
});

// Spec: a pinned item changed in DMW is shown as differing from upstream; under a licence that allows no changed
// copies the review says DMW won't publish it, unless its owners' recorded permission covers publishing changes
// (the orchestrator, 9 Dec: a permission has a scope, and covers publishing changes only where it says so). One DMW may
// publish asks nothing of the reviewer and waits for the merged card (F7, 15 Dec: "Show it on this page only when the
// item cannot be published").
it("says an item changed away from its upstream file won't be published while its licence forbids it, and nothing else", async () => {
  await i18n.changeLanguage("en");

  const refused = shown(fictionalReview({ upstreamChanges: [changed()] }));
  const scope = "Use for the fictional projects' purposes";
  const inScope = shown(
    fictionalReview({
      upstreamChanges: [
        changed({
          permission: {
            grantedBy: "Fictional Ontology Team",
            grantedOn: "2026-12-09",
            scope,
            allowsPublishingChanges: false,
          },
        }),
      ],
    }),
  );
  const permitted = shown(
    fictionalReview({
      upstreamChanges: [
        changed({
          shareable: true,
          permission: {
            grantedBy: "Fictional Ontology Team",
            grantedOn: "2026-12-09",
            scope,
            allowsPublishingChanges: true,
          },
        }),
      ],
    }),
  );

  expect(refused).toContain("now differs from the upstream file it was taken from (CC BY-NC-ND 4.0)");
  expect(refused).toContain("publish it: its licence allows no changed copies");
  expect(inScope).toContain("publish it: its licence allows no changed copies");
  expect(inScope).toContain("(Fictional Ontology Team, 2026-12-09): Use for the fictional projects");
  expect(permitted).toBe("");
});
