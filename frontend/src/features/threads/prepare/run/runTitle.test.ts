import type { TFunction } from "i18next";
import { expect, it } from "vitest";
import { runTitle } from "./runTitle";

// Spec: F31 (the title is generated) and the #104 hand-over of 28 Nov: the title counts documents, not entries.
const t = ((key: string, options?: Record<string, unknown>) =>
  `${key} ${JSON.stringify(options ?? {})}`) as unknown as TFunction;
const vita = { documentId: "vita-1", version: "v1" };

it("names the one document and the subject regest when a regest starts with its head", () => {
  const title = runTitle(
    "Annotate",
    [
      { document: vita, label: "Vita", segmentPath: "subentry.2" },
      { document: vita, label: "Vita", segmentPath: "head" },
    ],
    t,
  );
  expect(title).toBe(
    `threads.prepare.run.titleOnDocument ${JSON.stringify({ name: "Annotate", document: "Vita #subentry.2" })}`,
  );
  // counts the documents of entries from several documents.
  {
    const other = { documentId: "vita-2", version: "v1" };
    const title = runTitle(
      "Annotate",
      [
        { document: vita, label: "Vita", segmentPath: "head" },
        { document: vita, label: "Vita", segmentPath: "subentry.1" },
        { document: other, label: "Other" },
      ],
      t,
    );
    expect(title).toBe(`threads.prepare.run.titleOnEntries ${JSON.stringify({ name: "Annotate", count: 2 })}`);
  }
});
