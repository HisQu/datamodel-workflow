import { beforeEach, describe, expect, it } from "vitest";
import i18n from "../../../i18n";
import type { WorkflowEditChoice } from "../../../api/content/versionDecoders";
import { workflowEditActions } from "./workflowEditActions";

const CHOICE: WorkflowEditChoice = {
  workflow: "w@blob",
  defaultEdit: "update",
  current: "1.2.0",
  updated: "1.3.0",
  updateUnavailable: null,
  reasons: ["step_versions_changed"],
  mayChangeMethod: true,
};

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

describe("update or derive, as two named buttons (F33, ADR-0033 D4)", () => {
  it("names both actions with the versions, the default as the primary one", () => {
    expect(
      workflowEditActions(i18n.t, CHOICE, "Extract claims").map(({ edit, primary, text }) => ({ edit, primary, text })),
    ).toEqual([
      { edit: "update", primary: true, text: "Update Extract claims to 1.3.0" },
      { edit: "derive", primary: false, text: "Save as a new process schema derived from Extract claims 1.2.0" },
    ]);
  });

  it("makes deriving primary and update unavailable, with its reason, for a library's Workflow", () => {
    const [update, derive] = workflowEditActions(
      i18n.t,
      { ...CHOICE, defaultEdit: "derive", updateUnavailable: "library" },
      "Extract claims",
    );
    expect(update).toMatchObject({ primary: false, unavailable: "library" });
    expect(derive).toMatchObject({ primary: true, unavailable: null });
  });
});
