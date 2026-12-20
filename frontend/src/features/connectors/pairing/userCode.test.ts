import { describe, expect, it } from "vitest";
import { parseUserCode } from "./userCode";

describe("parseUserCode", () => {
  // A character that never appears in a code (a vowel, a digit) is named; an empty field is told from a wrong length.
  it.each([
    ...["WDJB-MJHT", "wdjbmjht", " wdjb mjht ", "WDJB--MJHT"].map(
      (text) => [text, { kind: "valid", userCode: "WDJB-MJHT" }] as const,
    ),
    ["WDJA-MJHT", { kind: "invalidCharacter", character: "A" }],
    ["WDJ1MJHT", { kind: "invalidCharacter", character: "1" }],
    [" - ", { kind: "empty" }],
    ["WDJB-MJH", { kind: "wrongLength", letterCount: 7 }],
    ["WDJB-MJHTB", { kind: "wrongLength", letterCount: 9 }],
  ] as const)("reads %j as the server does: %j", (text, expected) => {
    expect(parseUserCode(text)).toEqual(expected);
  });
});
