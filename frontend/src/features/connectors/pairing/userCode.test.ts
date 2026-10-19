import { describe, expect, it } from "vitest";
import { parseUserCode } from "./userCode";

describe("parseUserCode", () => {
  it.each(["WDJB-MJHT", "wdjbmjht", " wdjb mjht ", "WDJB--MJHT"])("accepts %j as the server does", (text) => {
    expect(parseUserCode(text)).toEqual({ kind: "valid", userCode: "WDJB-MJHT" });
  });

  it("reports a character that never appears in a code, such as a vowel or a digit", () => {
    expect(parseUserCode("WDJA-MJHT")).toEqual({ kind: "invalidCharacter", character: "A" });
    expect(parseUserCode("WDJ1MJHT")).toEqual({ kind: "invalidCharacter", character: "1" });
  });

  it("tells an empty field from a code of the wrong length", () => {
    expect(parseUserCode(" - ")).toEqual({ kind: "empty" });
    expect(parseUserCode("WDJB-MJH")).toEqual({ kind: "wrongLength", letterCount: 7 });
    expect(parseUserCode("WDJB-MJHTB")).toEqual({ kind: "wrongLength", letterCount: 9 });
  });
});
