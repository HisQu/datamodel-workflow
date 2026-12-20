// @vitest-environment happy-dom
// Spec: F124's contract (PRV-059) accepts a readable name, explains its saved ID live,
// refuses unusable names in its own words before sending, and shows existing conflict errors.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../i18n";
import KeyForm from "./KeyForm";

let host: HTMLDivElement;
let root: Root;
let requests: Record<string, unknown>[];
let conflict: boolean;
const added = vi.fn();

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  requests = [];
  conflict = false;
  added.mockClear();
  vi.stubGlobal(
    "fetch",
    vi.fn(async (_url: string, init: RequestInit) => {
      await Promise.resolve();
      if (typeof init.body !== "string") throw new Error("Expected a JSON request body");
      const body = JSON.parse(init.body) as Record<string, unknown>;
      requests.push(body);
      if (conflict)
        return Response.json(
          {
            type: "urn:dmw:error:resource_already_exists",
            title: "Conflict",
            status: 409,
            detail: "An active server key has this route name; revoke it first.",
            instance: "/api/server-keys/keys",
            code: "resource_already_exists",
            request_id: "",
            details: { route_id: body["route_id"] },
          },
          { status: 409, headers: { "Content-Type": "application/problem+json" } },
        );
      return Response.json({
        key_id: "fictional-key",
        route_id: body["route_id"],
        api: body["api"],
        base_url: body["base_url"],
        budget_calls: body["budget_calls"],
        budget_tokens: body["budget_tokens"],
        models: [],
        hint: "0000",
        state: "active",
        usage: { period: "2026-10", used_calls: 0, used_tokens: 0, reserved_calls: 0, unknown_calls: 0 },
        added_at: "2026-10-29T08:00:00Z",
      });
    }),
  );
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
});

async function render(language: string) {
  await i18n.changeLanguage(language);
  await act(async () => {
    root.render(createElement(KeyForm, { onAdded: added }));
    await Promise.resolve();
  });
}
const nameInput = () => host.querySelector("input") as HTMLInputElement;
async function type(input: HTMLInputElement, text: string) {
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(input, text);
    input.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
}
async function submit() {
  await act(async () => {
    host.querySelector("form")?.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    await Promise.resolve();
  });
}

it.each([
  ["en", "Saved as: anthropic-server", "Saved as: openai-server"],
  ["de", "Wird gespeichert als: anthropic-server", "Wird gespeichert als: openai-server"],
])("explains the saved ID live in %s and sends that ID", async (language, first, next) => {
  await render(language);
  expect(nameInput().placeholder).toBe("Anthropic Server");
  expect(nameInput().hasAttribute("pattern")).toBe(false);
  await type(nameInput(), "Anthropic Server");
  const hint = document.getElementById(nameInput().getAttribute("aria-describedby") ?? "");
  expect(hint?.textContent).toBe(first);
  await type(nameInput(), "OpenAI Server");
  expect(hint?.textContent).toBe(next);
  await type(host.querySelector("input[type=password]") as HTMLInputElement, "fictional-key-0000");
  await submit();
  expect(requests).toMatchObject([{ route_id: "openai-server" }]);
  expect(added).toHaveBeenCalledOnce();
  expect(nameInput().value).toBe("");
});

it.each([
  ["en", "Use a name that starts with a letter (A–Z) or digit (0–9)."],
  ["de", "Beginne den Namen mit einem Buchstaben (A–Z) oder einer Ziffer (0–9)."],
])("explains an unusable name before submission in %s", async (language, message) => {
  await render(language);
  for (const name of ["💡", "_Server", "   "]) {
    await type(nameInput(), name);
    expect(host.textContent).toContain(message);
    expect(nameInput().getAttribute("aria-invalid")).toBe("true");
    await submit();
    expect(requests).toHaveLength(0);
  }
  await type(nameInput(), "");
  await submit();
  expect(host.textContent).toContain(message);
  expect(requests).toHaveLength(0);
});

// Spec: F124 review S1 requires the server's existing instruction to revoke the key first
// to remain visible in either locale, without a second local recovery formatter.
it.each([
  ["en", "Something with this name or address exists already."],
  ["de", "Etwas mit diesem Namen oder dieser Adresse gibt es bereits."],
])("preserves the server's conflict recovery instruction in the %s form", async (language, message) => {
  conflict = true;
  await render(language);
  await type(nameInput(), "Anthropic Server");
  await type(host.querySelector("input[type=password]") as HTMLInputElement, "fictional-key-0000");
  await submit();
  const alert = host.querySelector("[role=alert]");
  expect(alert?.textContent).toContain(message);
  const explanation = [...(alert?.querySelectorAll("p") ?? [])].find((paragraph) =>
    paragraph.textContent.includes("An active server key has this route name; revoke it first."),
  );
  expect(explanation).toBeDefined();
  expect(explanation?.closest("details")).toBeNull();
  expect(nameInput().value).toBe("Anthropic Server");
  expect(added).not.toHaveBeenCalled();
});
