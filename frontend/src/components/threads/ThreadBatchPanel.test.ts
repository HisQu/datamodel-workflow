import { parseBatchDocuments } from "./ThreadBatchPanel";

test("batch document input keeps exact IDs and rejects duplicate or oversized work", () => {
  expect(parseBatchDocuments(" RG 1\nRG 2,RG 3 ")).toEqual(["RG 1", "RG 2", "RG 3"]);
  expect(() => parseBatchDocuments("RG 1\nRG 1")).toThrow();
  expect(() => parseBatchDocuments(Array.from({ length: 21 }, (_, i) => `RG ${i}`).join("\n"))).toThrow();
});
