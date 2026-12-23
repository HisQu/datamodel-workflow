import { describe, expect, it, vi } from "vitest";
import { readChangeSetHead } from "../../../api/content/changeSetsApi";
import type { ThreadEntry } from "../../../api/threads/liveMessages";
import { readEntries, readThread } from "../../../api/threads/threadsApi";
import { formatSliceAddress, parseSliceAddress } from "../../../shared/routing/sliceAddress";
import { readSliceLens, sliceOfEntries } from "./sliceLens";

vi.mock("../../../api/threads/threadsApi", () => ({
  ENTRIES_PAGE_LIMIT: 2,
  readEntries: vi.fn(),
  readThread: vi.fn(),
}));
vi.mock("../../../api/content/changeSetsApi", () => ({ readChangeSetHead: vi.fn() }));

// Spec: decisions-frontend.md F95. The ontology slice a modelling run selected can be browsed in
// the Data model, and compared with the model as the run's change set would leave it.

const THREAD = "0192f0e2-eeee-7000-8000-000000000001";
const EX = "http://example.invalid/slice#";

function output(number: number, output: unknown): ThreadEntry {
  return {
    number,
    payload: { kind: "step_output", turn_id: "turn-1", part: "terms", output },
  } as unknown as ThreadEntry;
}

const terms = (iris: readonly string[]) => ({
  output_kind: "value",
  value_kind: "term_cards",
  digest: "sha256-jcs:x",
  value: iris.map((iri) => ({ iri })),
});
const changeSet = (id: string, head: string) => ({
  output_kind: "change_set",
  change_set_id: id,
  head,
  collection: "project_content",
});

describe("sliceLens", () => {
  it("names a step output by its Thread and entry, and reads that address back", () => {
    const address = { threadId: THREAD, entry: 14 };
    expect(parseSliceAddress(formatSliceAddress(address))).toEqual(address);
    expect(parseSliceAddress("no-entry")).toBeNull();
    expect(parseSliceAddress(`${THREAD}.0`)).toBeNull();
  });

  it("takes the slice's terms from its entry and the newest change set proposed after it", () => {
    const entries = [
      output(9, changeSet("cs-before", "a1")),
      output(10, terms([`${EX}Cleric`, `${EX}Diocese`])),
      output(12, changeSet("cs-1", "b2")),
      output(15, changeSet("cs-2", "c3")),
    ];
    const slice = sliceOfEntries({ threadId: THREAD, entry: 10 }, entries);
    expect(slice?.iris).toEqual(new Set([`${EX}Cleric`, `${EX}Diocese`]));
    expect(slice?.proposed).toEqual({ changeSetId: "cs-2", head: "c3" });
    // is no slice when the entry holds no ontology terms.
    expect(sliceOfEntries({ threadId: THREAD, entry: 12 }, [output(12, changeSet("cs-1", "b2"))])).toBeNull();
  });

  it("reads every entry after the slice, page by page, and shows the change set at its head now (Sol S3, S5)", async () => {
    const entries = [
      output(10, terms([`${EX}Cleric`])),
      output(11, { output_kind: "value", value_kind: "text", digest: "sha256-jcs:y", value: "talk" }),
      output(12, changeSet("cs-1", "b2")),
    ];
    vi.mocked(readThread).mockResolvedValue({
      title: "Fictional run",
      bindings: { content_version: `0192f0e2-ffff-7000-8000-000000000001@${"c".repeat(40)}` },
    } as never);
    vi.mocked(readEntries).mockImplementation((_thread, after, limit) =>
      Promise.resolve({
        entries: entries.filter((entry) => entry.number > after).slice(0, limit),
        lastEntryNumber: 12,
      }),
    );
    vi.mocked(readChangeSetHead).mockResolvedValue("e5");
    const lens = await readSliceLens({ threadId: THREAD, entry: 10 }, new AbortController().signal);
    expect(lens?.proposed).toEqual({ changeSetId: "cs-1", head: "e5" });
    expect(lens?.baseCommit).toBe("c".repeat(40));
  });
});
