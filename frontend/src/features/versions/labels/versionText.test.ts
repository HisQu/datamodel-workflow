import { beforeEach, describe, expect, it } from "vitest";
import i18n from "../../../i18n";
import { CHANGE_REASONS, type VersionLabel } from "../../../api/content/versionDecoders";
import type { PlanRow } from "../merge/versionConfirmation";
import { planRowText, versionLabelText, versionOptionText } from "./versionText";

const LABEL: VersionLabel = {
  itemId: null,
  version: "1.3.0",
  reference: "c0ffee@0123456789abcdef0123456789abcdef01234567",
  changeLine: "Better date handling",
  bump: "minor",
  reasons: ["prompt_text_changed"],
  confirmed: true,
  labelledAt: "2026-10-27T09:00:00Z",
};

const row = (overrides: Partial<PlanRow>): PlanRow => ({
  itemId: "extract",
  status: "bump",
  current: "1.2.0",
  proposed: "1.3.0",
  proposal: "minor",
  reasons: ["steps_added", "prompt_text_changed", "steps_added"],
  mayChangeMethod: true,
  versionsByBump: {},
  ...overrides,
});

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

describe("how a version reads (ADR-0033 D1)", () => {
  it("names a version by name and number, the project content by its own name", () => {
    expect(versionLabelText(i18n.t, "Extract claims", "1.2.0")).toBe("Extract claims 1.2.0");
    expect(versionLabelText(i18n.t, null, "1.3.0")).toBe("Project content 1.3.0");
  });

  it("shows a version in a list by label and change line, never by its reference", () => {
    const text = versionOptionText(i18n.t, null, LABEL, ["Newest"], "en");
    expect(text.startsWith("Newest · Project content 1.3.0 · Better date handling · ")).toBe(true);
    expect(text).not.toContain("0123456");
  });

  it("says what a merge row proposes and why, each reason once", async () => {
    expect(planRowText(i18n.t, row({}), "en")).toBe("Draft based on 1.2.0 · proposes 1.3.0 · steps added and prompt text changed");
    expect(planRowText(i18n.t, row({ status: "new", current: null }), "en")).toBe("New: starts at 1.0.0");
    await i18n.changeLanguage("de");
    expect(planRowText(i18n.t, row({ reasons: ["steps_added"] }), "de")).toBe("Entwurf auf Basis von 1.2.0 · schlägt 1.3.0 vor · Schritte hinzugefügt");
  });

  it("has words for every reason DMW gives, in English and German", () => {
    for (const language of ["en", "de"]) {
      const missing = CHANGE_REASONS.filter((reason) => !i18n.exists(`versions.reasons.${reason}`, { lng: language }));
      expect(missing, language).toEqual([]);
    }
  });
});
