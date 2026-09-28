import { parseBatchDocuments } from "./ThreadBatchPanel";

test("batch document input keeps exact IDs and rejects duplicate or oversized work", () => {
  expect(parseBatchDocuments(" RG 1\nRG 2,RG 3 ", 20)).toEqual(["RG 1", "RG 2", "RG 3"]);
  expect(parseBatchDocuments("RG 1\r\nRG 2", 2)).toEqual(["RG 1", "RG 2"]);
  expect(() => parseBatchDocuments("RG 1\nRG 1", 20)).toThrow();
  expect(() => parseBatchDocuments(Array.from({ length: 21 }, (_, i) => `RG ${i}`).join("\n"), 20)).toThrow();
  expect(parseBatchDocuments("RG 1\nRG 2", 2)).toEqual(["RG 1", "RG 2"]);
  expect(() => parseBatchDocuments("RG 1\nRG 2\nRG 3", 2)).toThrow();
});
