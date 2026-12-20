// @vitest-environment happy-dom
import { createInstance } from "i18next";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { I18nextProvider } from "react-i18next";
import { afterEach, expect, it, vi } from "vitest";
import type { AgentSignOutAction, AgentSignOutOutcome } from "../../../api/connectorsApi";
import { ENGLISH, GERMAN } from "../../../i18n/localeResources";
import AgentAccountOnPc from "./AgentAccountOnPc";

const api = vi.hoisted(() => ({
  startAgentSignOut:
    vi.fn<
      (
        connectorId: string,
        agentId: string,
        action: AgentSignOutAction,
        ownLogin: boolean,
      ) => Promise<AgentSignOutOutcome>
    >(),
}));
vi.mock("../../../api/connectorsApi", () => ({ startAgentSignOut: api.startAgentSignOut }));

async function settle() {
  for (let round = 0; round < 5; round += 1) await Promise.resolve();
}

afterEach(() => {
  vi.unstubAllGlobals();
  api.startAgentSignOut.mockReset();
  document.body.innerHTML = "";
});

async function rendered(language: "en" | "de") {
  const i18n = createInstance();
  await i18n.init({
    lng: language,
    resources: { en: { translation: ENGLISH }, de: { translation: GERMAN } },
    interpolation: { escapeValue: false },
  });
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  document.body.append(container);
  const root = createRoot(container);
  await act(async () => {
    root.render(
      createElement(
        I18nextProvider,
        { i18n },
        createElement(AgentAccountOnPc, {
          connectorId: "fictional-pc",
          pc: "Fictional laptop",
          agentId: "codex",
          agentName: "Codex",
        }),
      ),
    );
    await settle();
  });
  const click = async (label: string) => {
    const button = [...document.body.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
    expect(button, label).toBeDefined();
    await act(async () => {
      button?.click();
      await settle();
    });
  };
  return {
    click,
    text: () => document.body.textContent,
    unmount: () =>
      act(async () => {
        root.unmount();
        await settle();
      }),
  };
}

// Spec: IM-CONNECTORS, 30 Nov 13:00: "i need to be able to logout of my account and login to another",
// from the web page, with no console. Changing the account says first that the browser's account is the one the
// new sign-in uses, and asks the PC only once confirmed.
it.each([
  [
    "en",
    "Sign in with another account on Fictional laptop",
    "the new sign-in uses the account signed in there",
    "Change account",
    "Its sign-in then opens there in the browser",
  ],
  [
    "de",
    "Auf Fictional laptop mit einem anderen Konto anmelden",
    "Die neue Anmeldung nutzt das Konto, das dort angemeldet ist",
    "Konto wechseln",
    "Danach öffnet sich dort die Anmeldung im Browser",
  ],
] as const)(
  "changes the account after saying which browser account it uses, in %s",
  async (language, open, explanation, confirm, started) => {
    api.startAgentSignOut.mockResolvedValue("started");
    const page = await rendered(language);
    try {
      await page.click(open);
      expect(page.text()).toContain(explanation);
      expect(api.startAgentSignOut).not.toHaveBeenCalled();
      await page.click(confirm);
      expect(api.startAgentSignOut).toHaveBeenCalledWith("fictional-pc", "codex", "change_account", false);
      expect(page.text()).toContain(started);
    } finally {
      await page.unmount();
    }
  },
);

// Spec: the brief's rule for the person's own login (orchestrator, 30 Nov): never signed out silently. The PC answers
// `own_login`; the page says what else it signs out, and only "Sign out anyway" asks again with own_login.
it("signs out the person's own login only after saying it signs it out for everything else on that PC", async () => {
  api.startAgentSignOut.mockResolvedValueOnce("own_login").mockResolvedValueOnce("started");
  const page = await rendered("en");
  try {
    await page.click("Sign out on Fictional laptop");
    await page.click("Sign out");
    expect(api.startAgentSignOut).toHaveBeenLastCalledWith("fictional-pc", "codex", "sign_out", false);
    expect(page.text()).toContain("for everything else too");
    expect(api.startAgentSignOut).toHaveBeenCalledTimes(1);
    await page.click("Sign out anyway");
    expect(api.startAgentSignOut).toHaveBeenLastCalledWith("fictional-pc", "codex", "sign_out", true);
    expect(page.text()).toContain("Signing Codex out on Fictional laptop");
  } finally {
    await page.unmount();
  }
});

// Spec: the brief, 30 Nov: a connector too old to sign agents out (0.1.12 and older) is told to update; its own page
// has no sign-out either, so nothing else is offered.
it("tells the person to update a connector too old to sign agents out", async () => {
  api.startAgentSignOut.mockResolvedValue("update_needed");
  const page = await rendered("en");
  try {
    await page.click("Sign out on Fictional laptop");
    await page.click("Sign out");
    expect(page.text()).toContain(
      "The DMW Connector on Fictional laptop is too old to sign agents out. Update it, then try again.",
    );
  } finally {
    await page.unmount();
  }
});
