// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it } from "vitest";
import type { RegistrationStatus } from "../../api/accountsApi";
import i18n from "../../i18n";
import RegistrationClosedNote from "./RegistrationClosedNote";
import { registrationOpen } from "./registrationOffer";

const OPEN: RegistrationStatus = { selfRegistration: "open", emailDelivery: true, closedBecause: null };

async function rendered(status: RegistrationStatus): Promise<string> {
  await i18n.changeLanguage("en");
  const container = document.createElement("div");
  const root = createRoot(container);
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await act(async () => {
    root.render(createElement(RegistrationClosedNote, { status }));
    await Promise.resolve();
  });
  const text = container.textContent;
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  return text;
}

// Spec: the package contract of open-installation-guards: at the account limit, or with the
// server low on disk, the sign-in pages offer no new account and say why in plain words.
it("offers no new account and says why while the limit or the disk closes sign-up", async () => {
  for (const closedBecause of ["account_limit", "storage_low"] as const) {
    const closed = { ...OPEN, closedBecause };
    expect(registrationOpen(closed)).toBe(false);
    expect(await rendered(closed)).toBe(i18n.t(`register.closedBecause.${closedBecause}`));
  }
});

// Spec: the same contract: open sign-up offers an account and says nothing more; "off" keeps
// its own text on the register page, not this note.
it("says nothing while sign-up is open or switched off", async () => {
  expect(registrationOpen(OPEN)).toBe(true);
  expect(await rendered(OPEN)).toBe("");
  expect(await rendered({ ...OPEN, selfRegistration: "off" })).toBe("");
});
