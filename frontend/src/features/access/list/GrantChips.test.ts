// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { PermissionChips } from "./GrantChips";

// Spec: walk 3 of 17 Nov: a group's row keeps its short chips (View, Propose, Data releases)
// while a join link's dialog lists the full names; hovering a chip gives its full name.
it("gives each permission chip its full name on hover", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  const container = document.createElement("div");
  const root = createRoot(container);
  const grants = (["view", "propose", "release"] as const).map((permission) => ({ permission, itemKind: null }));
  await act(async () => {
    root.render(createElement(PermissionChips, { grants, itemKinds: [] }));
    await Promise.resolve();
  });

  expect([...container.querySelectorAll("span")].map((chip) => [chip.textContent, chip.title])).toEqual(
    ["view", "propose", "release"].map((permission) => [
      i18n.t(`access.short.${permission}`),
      i18n.t(`access.permissions.${permission}`),
    ]),
  );
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  vi.unstubAllGlobals();
});
