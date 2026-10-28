import { describe, expect, it } from "vitest";
import type { ThreadEntry } from "../../../api/threads/liveMessages";
import { formatSliceAddress, parseSliceAddress, sliceOfEntries } from "./sliceLens";

// Spec: decisions-frontend.md F95. The ontology slice a modelling run selected can be browsed in
// the Data model, and compared with the model as the run's change set would leave it.

const THREAD = "0192f0e2-eeee-7000-8000-000000000001";
const EX = "http://example.invalid/slice#";

function output(number: number, output: unknown): ThreadEntry {
  return { number, payload: { kind: "step_output", turn_id: "turn-1", part: "terms", output } } as unknown as ThreadEntry;
}

const terms = (iris: readonly string[]) => ({ output_kind: "value", value_kind: "term_cards", digest: "sha256-jcs:x", value: iris.map((iri) => ({ iri })) });
const changeSet = (id: string, head: string) => ({ output_kind: "change_set", change_set_id: id, head, collection: "project_content" });

describe("sliceLens", () => {
  it("names a step output by its Thread and entry, and reads that address back", () => {
    const address = { threadId: THREAD, entry: 14 };
    expect(parseSliceAddress(formatSliceAddress(address))).toEqual(address);
    expect(parseSliceAddress("no-entry")).toBeNull();
    expect(parseSliceAddress(`${THREAD}.0`)).toBeNull();
  });

  it("takes the slice's terms from its entry and the newest change set proposed after it", () => {
    const entries = [output(9, changeSet("cs-before", "a1")), output(10, terms([`${EX}Cleric`, `${EX}Diocese`])), output(12, changeSet("cs-1", "b2")), output(15, changeSet("cs-2", "c3"))];
    const slice = sliceOfEntries({ threadId: THREAD, entry: 10 }, entries);
    expect(slice?.iris).toEqual(new Set([`${EX}Cleric`, `${EX}Diocese`]));
    expect(slice?.proposed).toEqual({ changeSetId: "cs-2", head: "c3" });
  });

  it("is no slice when the entry holds no ontology terms", () => {
    expect(sliceOfEntries({ threadId: THREAD, entry: 12 }, [output(12, changeSet("cs-1", "b2"))])).toBeNull();
  });
});
