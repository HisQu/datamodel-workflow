import { parseRegestIdsInput } from "./regestIdParser";

describe("parseRegestIdsInput", () => {
  it("parses single ids and ranges", () => {
    const parsed = parseRegestIdsInput(`
      10300077-10300078
      10600088
    `);

    expect(parsed).toEqual(["10300077", "10300078", "10600088"]);
  });

  it("deduplicates ids while keeping order", () => {
    const parsed = parseRegestIdsInput(`
      10300077
      10300077-10300078
      10300078
    `);

    expect(parsed).toEqual(["10300077", "10300078"]);
  });

  it("throws on invalid lines", () => {
    expect(() => parseRegestIdsInput("abc")).toThrow("Ungueltige Regest-ID");
  });
});
