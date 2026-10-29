import { describe, expect, it } from "vitest";
import type { ListedConnector } from "../../../api/connectorsApi";
import { thisPcViewOf } from "./thisPc";

function pc(connectorId: string): ListedConnector {
  return { connectorId, name: `fictional-${connectorId}` } as ListedConnector;
}

describe("which PC this browser is on (F78, F86; W-06 design B)", () => {
  it("is the one paired PC, as F78 settled, or the PC that marked this browser at pairing", () => {
    expect(thisPcViewOf([pc("a")], null)).toMatchObject({ kind: "this_pc", pc: { connectorId: "a" }, others: [] });
    expect(thisPcViewOf([pc("a"), pc("b")], "b")).toMatchObject({ kind: "this_pc", pc: { connectorId: "b" }, others: [{ connectorId: "a" }] });
  });

  it("asks once among several PCs with no mark, and takes a revoked PC's mark for none", () => {
    expect(thisPcViewOf([pc("a"), pc("b")], null).kind).toBe("ask");
    expect(thisPcViewOf([pc("a"), pc("b")], "gone").kind).toBe("ask");
  });

  it("keeps the person's 'none of them', also with one PC, and has nothing to show without a PC", () => {
    expect(thisPcViewOf([pc("a")], "none").kind).toBe("not_here");
    expect(thisPcViewOf([pc("a"), pc("b")], "none").kind).toBe("not_here");
    expect(thisPcViewOf([], "a").kind).toBe("no_pc");
  });
});
