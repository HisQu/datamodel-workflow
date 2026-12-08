import { beforeEach, describe, expect, it } from "vitest";
import i18n from "../../../i18n";
import { mergeApprovalText } from "./decisionLabels";

const NAMES: Record<string, string> = { ada: "Ada Fiktiv", ben: "Ben Erdacht" };
const nameOf = (userId: string) => NAMES[userId] ?? userId;

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

describe("a merge record's wording (app audit F)", () => {

  it("names the curators who approved it, never curators in general", async () => {
    expect(mergeApprovalText(["ada", "ben"], nameOf, i18n.t, "en")).toBe("after approval by Ada Fiktiv and Ben Erdacht");
    await i18n.changeLanguage("de");
    expect(mergeApprovalText(["ada"], nameOf, i18n.t, "de")).toBe("nach Freigabe durch Ada Fiktiv");
  });

  it("says a merge had no separate approval when nobody approved the merged version", async () => {
    expect(mergeApprovalText([], nameOf, i18n.t, "en")).toBe("without a separate approval");
    await i18n.changeLanguage("de");
    expect(mergeApprovalText([], nameOf, i18n.t, "de")).toBe("ohne gesonderte Freigabe");
  });
});
