import { describe, expect, it } from "vitest";

import { pairingPageToOpen } from "../../src/cli/commands/pairCommand.js";

const origin = "https://dmw.example.invalid";
const page = `${origin}/connectors/pair?code=FICT-IONA`;

describe("the consent page pair opens in the browser (connector.md CN-2)", () => {
  it("opens the paired server's page by default, marked as opened on this PC (W-06)", () => {
    expect(pairingPageToOpen(page, origin, { noBrowser: false, openBrowser: "on_request" })).toBe(`${page}&on_this_pc=1`);
  });

  it("only prints it with --no-browser or open_browser = never", () => {
    expect(pairingPageToOpen(page, origin, { noBrowser: true, openBrowser: "on_request" })).toBeNull();
    expect(pairingPageToOpen(page, origin, { noBrowser: false, openBrowser: "never" })).toBeNull();
  });

  it("never opens a page of another server", () => {
    expect(pairingPageToOpen("https://attacker.example.invalid/pair", origin, { noBrowser: false, openBrowser: "on_request" })).toBeNull();
    expect(pairingPageToOpen("not a url", origin, { noBrowser: false, openBrowser: "on_request" })).toBeNull();
  });
});
