// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { readServerReadiness } from "../api/healthApi";
import i18n from "../i18n";
import ConnectionIndicator from "./ConnectionIndicator";

vi.mock("../api/healthApi", () => ({ readServerReadiness: vi.fn() }));

let host: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  vi.useFakeTimers();
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
  vi.unstubAllGlobals();
  vi.useRealTimers();
  await i18n.changeLanguage("en");
});

/** The indicator's label and the explanation screen readers and its tooltip give. */
function shown(): { label: string; explanation: string } {
  const button = host.querySelector("button");
  if (button === null) throw new Error("Missing button");
  const explanation = document.getElementById(button.getAttribute("aria-describedby") ?? "")?.textContent ?? "";
  return { label: host.textContent.replace(explanation, ""), explanation };
}

// Spec (live, 30 Nov; Sol rounds 3 and 4): a proxy holds a request up to 120 s, longer than the 30 s
// between checks; a check whose answer does not come before the next one says, in English and German,
// that it got no answer in time: not "checking" for ever or the last verdict, never an unreachable
// server, and never one known to run, since a large import may hold a healthy one.
it("says a readiness check that gets no answer before the next check got no answer in time, in English and German", async () => {
  vi.mocked(readServerReadiness).mockImplementation(
    (signal) =>
      new Promise((_resolve, reject) => {
        signal?.addEventListener("abort", () => {
          reject(new DOMException("Aborted", "AbortError"));
        });
      }),
  );
  await act(async () => {
    root.render(createElement(ConnectionIndicator));
    await Promise.resolve();
  });
  expect(shown().label).toContain("Checking");

  await act(async () => {
    await vi.advanceTimersByTimeAsync(30_000);
  });

  const english = shown();
  expect(english.label).toContain("No answer in time");
  expect(english.explanation).toBe(
    "DMW's check of the server got no answer in time. The server may be busy, for example with a large import, or out of reach; DMW keeps checking. If this goes on, please report it.",
  );
  await act(async () => {
    await i18n.changeLanguage("de");
  });
  const german = shown();
  expect(german.label).toContain("Keine rechtzeitige Antwort");
  expect(german.explanation).toBe(
    "Die Prüfung des DMW-Servers hat nicht rechtzeitig eine Antwort bekommen. Vielleicht ist er ausgelastet, etwa durch einen großen Import, oder nicht erreichbar; DMW prüft weiter. Hält das an, melden Sie es bitte.",
  );
});
