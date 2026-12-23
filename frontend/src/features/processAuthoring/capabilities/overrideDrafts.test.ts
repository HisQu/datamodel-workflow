import { describe, expect, it } from "vitest";
import { draftOfQuery, NEW_OVERRIDES, prefillQuery, valueOfText } from "./overrideDrafts";

describe("capability override drafts (capabilities.md CAP-4)", () => {
  it("opens with the entry the go-live dialog named", () => {
    const query = prefillQuery({
      routeKind: "api_key",
      routeMatch: "chat-ai.example.invalid",
      modelMatch: "fictional-open-70b",
      key: "context_tokens",
      value: 32000,
    });
    expect(draftOfQuery(new URLSearchParams(query)).entries).toEqual([
      {
        route_kind: "api_key",
        route_match: "chat-ai.example.invalid",
        model_match: "fictional-open-70b",
        key: "context_tokens",
        value: 32000,
        note: "",
      },
    ]);
  });

  it("opens empty for a query that names no capability", () => {
    expect(draftOfQuery(new URLSearchParams("route_kind=agent"))).toEqual(NEW_OVERRIDES);
    expect(draftOfQuery(new URLSearchParams("route_kind=elsewhere&key=tools"))).toEqual(NEW_OVERRIDES);
  });

  it("reads typed text by the key's type", () => {
    expect(valueOfText("boolean", "false")).toBe(false);
    expect(valueOfText("integer", "128000")).toBe(128000);
    expect(valueOfText("integer", "lots")).toBe(0);
    expect(valueOfText("string", "high")).toBe("high");
  });
});
