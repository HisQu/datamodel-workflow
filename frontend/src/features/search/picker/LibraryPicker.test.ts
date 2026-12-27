// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { refused } from "../../../api/access/decisionFixtures";
import i18n from "../../../i18n";
import { searchLibrary, type LibrarySearchItem } from "../../../api/content/searchApi";
import { TYPING_PAUSE_MILLISECONDS } from "../../../shared/loading/afterTypingPause";
import LibraryPicker from "./LibraryPicker";

vi.mock("../../../api/content/searchApi", async (original) => ({ ...(await original()), searchLibrary: vi.fn() }));

const artifact = (name: string, contentType: string): LibrarySearchItem => ({
  kind: "artifact",
  reference: `${name}@${"b".repeat(40)}`,
  name,
  contentType,
  snippet: null,
});
const ARTIFACTS = [
  artifact("Abbey glossary", "glossary"),
  artifact("Reading notes", "markdown"),
  artifact("Style guide", "markdown"),
];
const KINDS = ["artifact"] as const;
const onPick = vi.fn<(item: LibrarySearchItem) => void>();
let host: HTMLDivElement;
let root: Root;

const settle = () =>
  act(async () => {
    await Promise.resolve();
    await Promise.resolve();
  });
const field = () => host.querySelector<HTMLInputElement>("input[role=combobox]");
const shownNames = () => [...host.querySelectorAll("[role=option] .font-medium")].map((name) => name.textContent);

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.mocked(searchLibrary).mockImplementation((_, request) =>
    Promise.resolve(
      ARTIFACTS.filter(
        (item) => request.contentTypes.length === 0 || request.contentTypes.includes(item.contentType ?? ""),
      ),
    ),
  );
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  await act(async () => {
    root.render(
      createElement(LibraryPicker, {
        projectId: "project",
        kinds: KINDS,
        buttonLabel: "Choose…",
        searchLabel: "Search artifacts",
        onPick,
      }),
    );
    await Promise.resolve();
  });
  await act(async () => {
    host.querySelector("button")?.click();
    await Promise.resolve();
  });
  await settle();
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  host.remove();
  vi.clearAllMocks();
  vi.useRealTimers();
});

it("lists the artifacts by name when opened, and the type filter asks the library search for that type only", async () => {
  expect(shownNames()).toEqual(["Abbey glossary", "Reading notes", "Style guide"]);
  const select = host.querySelector("select");
  if (select === null) throw new Error("Missing filter");
  expect([...select.options].map((option) => option.textContent)).toEqual(["Everything", "glossary", "markdown"]);
  await act(async () => {
    select.value = "type:markdown";
    select.dispatchEvent(new Event("change", { bubbles: true }));
    await Promise.resolve();
  });
  await settle();
  expect(shownNames()).toEqual(["Reading notes", "Style guide"]);
  expect(vi.mocked(searchLibrary).mock.lastCall?.[1]).toMatchObject({
    query: "",
    kinds: ["artifact"],
    contentTypes: ["markdown"],
  });
});

it("searches in DMW's syntax after a typing pause, and Down then Enter takes the item and closes", async () => {
  vi.useFakeTimers();
  const input = field();
  if (input === null) throw new Error("Missing search field");
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(input, '"reading notes"');
    input.dispatchEvent(new Event("input", { bubbles: true }));
    await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
  });
  await settle();
  expect(vi.mocked(searchLibrary).mock.lastCall?.[1]).toMatchObject({ query: '"reading notes"', kinds: ["artifact"] });
  await act(async () => {
    input.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true }));
    await Promise.resolve();
  });
  await act(async () => {
    input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    await Promise.resolve();
  });
  expect(onPick).toHaveBeenCalledWith(ARTIFACTS[1]);
  expect(field()).toBeNull();
});

// Spec: accounts.md GS-8: what may not be chosen says why. A permission or a condition withdrawn
// while the panel is open closes it, so nothing is chosen that the server would refuse; it opens
// again only when the person opens it.
it.each([
  ["a condition", { unavailable: "Nothing can be chosen now." }, "Nothing can be chosen now."],
  ["a permission", { requires: refused() }, "You don't have the permission this needs."],
])("closes an open panel for good once %s it needs is withdrawn", async (_, withdrawn, why) => {
  const props = { projectId: "project", kinds: KINDS, buttonLabel: "Choose…", searchLabel: "Search artifacts", onPick };
  const renderWith = (more: Partial<Parameters<typeof LibraryPicker>[0]>) =>
    act(async () => {
      root.render(createElement(LibraryPicker, { ...props, ...more }));
      await Promise.resolve();
    });
  expect(field()).not.toBeNull();
  await renderWith(withdrawn);
  expect(field()).toBeNull();
  expect(host.querySelector("button")?.getAttribute("aria-disabled")).toBe("true");
  expect(host.textContent).toContain(why);
  await renderWith({});
  expect(field()).toBeNull();
});
