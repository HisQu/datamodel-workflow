// @vitest-environment happy-dom
// Spec: F78, W-06: renaming a PC keeps the trimmed name at the server, closes the field, and only then tells the PC
// list, so a list refresh that throws leaves the field closed (the order PcRename had before RenameInPlace).
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import { renameConnector, type ListedConnector } from "../../../api/connectorsApi";
import type * as ConnectorsApi from "../../../api/connectorsApi";
import i18n from "../../../i18n";
import PcRename from "./PcRename";

vi.mock("../../../api/connectorsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof ConnectorsApi>()),
  renameConnector: vi.fn(),
}));

const CONNECTOR = {
  connectorId: "fictional-pc",
  name: "Fictional laptop",
  givenName: null,
  device: { label: "fictional-device" },
} as unknown as ListedConnector;

function button(container: HTMLElement, name: string): HTMLButtonElement {
  const found = [...container.querySelectorAll("button")].find((each) => each.textContent === name);
  if (found === undefined) throw new Error(`No button ${name}`);
  return found;
}

it("closes the field before the PC list is told, even when telling it throws", async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.mocked(renameConnector).mockResolvedValue(CONNECTOR);
  const onRenamed = vi.fn(() => {
    throw new Error("The list could not be refreshed");
  });
  const container = document.createElement("div");
  document.body.append(container);
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(createElement(PcRename, { connector: CONNECTOR, onRenamed }));
      await Promise.resolve();
    });
    await act(async () => {
      button(container, "Rename").click();
      await Promise.resolve();
    });
    const input = container.querySelector("input");
    if (input === null) throw new Error("No name field");
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(input, "  Fictional desk ");
      input.dispatchEvent(new Event("input", { bubbles: true }));
      await Promise.resolve();
    });
    await act(async () => {
      button(container, "Save name").click();
      await Promise.resolve();
    });

    expect(renameConnector).toHaveBeenCalledExactlyOnceWith("fictional-pc", "Fictional desk");
    expect(onRenamed).toHaveBeenCalledOnce();
    expect(container.querySelector("input")).toBeNull();
  } finally {
    await act(async () => {
      root.unmount();
      container.remove();
      await Promise.resolve();
    });
  }
});
