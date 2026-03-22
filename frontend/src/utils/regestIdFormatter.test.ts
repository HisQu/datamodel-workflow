import {
  formatRegestId,
  formatRegestIdShort,
  normalizeRegestIdInput,
} from "./regestIdFormatter";

describe("regetsIdFormatter", () => {
  describe("normalizeRegestIdInput", () => {
    it("accepts valid long-form ids unchanged", () => {
      expect(normalizeRegestIdInput("10300057")).toBe("10300057");
      expect(normalizeRegestIdInput("10100001")).toBe("10100001");
    });

    it("converts short-form ids to long form", () => {
      expect(normalizeRegestIdInput("3/57")).toBe("10300057");
      expect(normalizeRegestIdInput("03/00057")).toBe("10300057");
      expect(normalizeRegestIdInput("1/1")).toBe("10100001");
    });
  });
});