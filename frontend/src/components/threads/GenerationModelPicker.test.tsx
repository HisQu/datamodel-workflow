import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ApiClient } from "../../api/client";
import GenerationModelPicker from "./GenerationModelPicker";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

const model = (connection_id: string) => ({ input_name: "same-model", provider: "openai",
  provider_model_id: "same-model", connection_id, connection_label: connection_id,
  display_name: "Same model", context_window_tokens: null, max_output_tokens: null,
  supports_tools: null, capability_source: "test", is_available: true });

test("personal model discovery is selected, paged and carries exact identity", async () => {
  const get = jest.fn().mockImplementation(async (url: string) => {
    if (url.startsWith("/api/runners?")) return { items: [], next_cursor: null };
    if (url.startsWith("/api/connections?")) {
      const after = new URLSearchParams(url.split("?")[1]).get("after");
      return after ? { items: [{ id: "personal-b", label: "Research B", provider: "openai", status: "active" }], next_cursor: null }
        : { items: [{ id: "personal-a", label: "Research A", provider: "openai", status: "active" }], next_cursor: "personal-a" };
    }
    const id = new URLSearchParams(url.split("?")[1]).get("connection_id");
    return { success: true, models: [model(id || "installation")],
      default_provider: "openai", default_model: "same-model" };
  });
  const api: ApiClient = { get, post: jest.fn(), put: jest.fn() };
  const onGenerate = jest.fn(async () => {});
  render(<GenerationModelPicker api={api} useCase="ontology" allowPersonal ownerId="owner"
    selectId="picker" buttonLabel="Run" busy={false} onGenerate={onGenerate} />);
  await waitFor(() => expect(screen.getByRole("option", { name: /Research A/ })).toBeTruthy());
  expect(screen.getByLabelText("threads.connection")).toHaveProperty("value", "");
  expect(screen.queryByRole("option", { name: "threads.installationConnection" })).toBeNull();
  expect(get.mock.calls.some(([url]) => String(url).startsWith("/api/models/catalog"))).toBe(false);
  expect(get).not.toHaveBeenCalledWith(expect.stringContaining("connection_id=personal-a"));
  fireEvent.click(screen.getByRole("button", { name: "threads.loadMoreConnections" }));
  await waitFor(() => expect(screen.getByRole("option", { name: /Research B/ })).toBeTruthy());
  fireEvent.change(screen.getByLabelText("threads.connection"), { target: { value: "personal-b" } });
  await waitFor(() => expect(get).toHaveBeenCalledWith(
    "/api/models/catalog?use_case=ontology&connection_id=personal-b"));
  await waitFor(() => expect(screen.getByRole("option", { name: "Same model (openai)" })).toBeTruthy());
  fireEvent.change(screen.getByLabelText("threads.model"), {
    target: { value: JSON.stringify(["api", "personal-b", "openai", "same-model"]) },
  });
  fireEvent.click(screen.getByRole("button", { name: "Run" }));
  expect(onGenerate).toHaveBeenCalledWith({ provider: "openai", model: "same-model", connection_id: "personal-b" });
});

test("an owner switch clears an already selected personal model before new metadata arrives", async () => {
  let finishNew!: (value: unknown) => void;
  const newList = new Promise(resolve => { finishNew = resolve; });
  let lists = 0;
  const get = jest.fn((url: string) => {
    if (url.startsWith("/api/runners?")) return Promise.resolve({ items: [], next_cursor: null });
    if (url.startsWith("/api/connections?")) return ++lists === 1
      ? Promise.resolve({ items: [{ id: "owner-a-key", label: "Owner A", provider: "openai", status: "active" }], next_cursor: null })
      : newList;
    return Promise.resolve({ success: true, models: [{ ...model("owner-a-key"), connection_id: "owner-a-key" }] });
  });
  const api = { get, post: jest.fn(), put: jest.fn() } as unknown as ApiClient;
  const props = { api, useCase: "ontology" as const, allowPersonal: true, selectId: "owner-change",
    buttonLabel: "Run", busy: false, onGenerate: jest.fn(async () => {}) };
  const view = render(<GenerationModelPicker {...props} ownerId="owner-a" />);
  await screen.findByRole("option", { name: /Owner A/ });
  fireEvent.change(screen.getByLabelText("threads.connection"), { target: { value: "owner-a-key" } });
  await screen.findByRole("option", { name: /Same model/ });
  fireEvent.change(screen.getByLabelText("threads.model"), {
    target: { value: JSON.stringify(["api", "owner-a-key", "openai", "same-model"]) },
  });
  expect((screen.getByRole("button", { name: "Run" }) as HTMLButtonElement).disabled).toBe(false);
  view.rerender(<GenerationModelPicker {...props} ownerId="owner-b" />);
  expect((screen.getByRole("button", { name: "Run" }) as HTMLButtonElement).disabled).toBe(true);
  expect(screen.getByLabelText("threads.connection")).toHaveProperty("value", "");
  finishNew({ items: [], next_cursor: null });
  await waitFor(() => expect(screen.queryByRole("option", { name: /Owner A/ })).toBeNull());
  expect(get.mock.calls.filter(([url]) => String(url).includes("connection_id=installation"))).toHaveLength(0);
});

test("legacy picker only requests installation catalogue", async () => {
  const get = jest.fn(async () => ({ success: true, models: [model("installation")] }));
  render(<GenerationModelPicker api={{ get, post: jest.fn(), put: jest.fn() } as unknown as ApiClient} useCase="ner"
    selectId="legacy" buttonLabel="Run" busy={false} onGenerate={async () => {}} />);
  await waitFor(() => expect(get).toHaveBeenCalledWith(
    "/api/models/catalog?use_case=ner&connection_id=installation"));
  expect(get).toHaveBeenCalledTimes(1);
  expect(screen.queryByLabelText("threads.connection")).toBeNull();
});

test("owner switch hides old connection choices and discards a late metadata page", async () => {
  let finishOld!: (value: { items: Array<{ id: string; label: string; provider: string; status: string }>; next_cursor: null }) => void;
  const oldPage = new Promise(resolve => { finishOld = resolve; });
  const get = jest.fn().mockImplementation((url: string) => url.startsWith("/api/connections?")
    ? get.mock.calls.filter(([path]) => String(path).startsWith("/api/connections?")).length === 1
      ? oldPage : Promise.resolve({ items: [{ id: "new-owner", label: "New owner", provider: "openai", status: "active" }], next_cursor: null })
    : url.startsWith("/api/runners?") ? Promise.resolve({ items: [], next_cursor: null })
      : Promise.resolve({ success: true, models: [model("installation")] }));
  const api = { get, post: jest.fn(), put: jest.fn() } as unknown as ApiClient;
  const view = render(<GenerationModelPicker api={api} useCase="ner" allowPersonal ownerId="old"
    selectId="owner-picker" buttonLabel="Run" busy={false} onGenerate={async () => {}} />);
  view.rerender(<GenerationModelPicker api={api} useCase="ner" allowPersonal ownerId="new"
    selectId="owner-picker" buttonLabel="Run" busy={false} onGenerate={async () => {}} />);
  await waitFor(() => expect(screen.getByRole("option", { name: /New owner/ })).toBeTruthy());
  finishOld({ items: [{ id: "old-owner", label: "Old owner", provider: "openai", status: "active" }], next_cursor: null });
  await waitFor(() => expect(screen.queryByRole("option", { name: /Old owner/ })).toBeNull());
});

test("only a ready online device exposes exact local models and explicit local routing", async () => {
  const get = jest.fn().mockImplementation(async (url: string) => {
    if (url.startsWith("/api/connections?")) return { items: [], next_cursor: null };
    if (url.startsWith("/api/runners?")) return { items: [
      { id: "not-ready", label: "Unverified", status: "active", online: true, ready: false },
      { id: "device-1", label: "Laptop", status: "active", online: true, ready: true },
    ], next_cursor: null };
    const params = new URLSearchParams(url.split("?")[1]);
    return { success: true, models: [params.get("connection_mode") === "local" ? {
      ...model("device-1"), provider: "anthropic", provider_model_id: "exact-sdk-model",
      display_name: "Exact SDK model", input_name: "exact-sdk-model", connection_mode: "local",
    } : model("installation")] };
  });
  const onGenerate = jest.fn(async () => {});
  render(<GenerationModelPicker api={{ get, post: jest.fn(), put: jest.fn() }} useCase="ontology"
    allowPersonal ownerId="owner" selectId="local-picker" buttonLabel="Run" busy={false}
    onGenerate={onGenerate} />);
  expect(await screen.findByRole("option", { name: /Laptop/ })).toBeTruthy();
  expect(screen.queryByRole("option", { name: /Unverified/ })).toBeNull();
  expect(screen.getByText("threads.localRunnerUnavailable")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("threads.connection"), { target: { value: "local:device-1" } });
  await waitFor(() => expect(get).toHaveBeenCalledWith(
    "/api/models/catalog?use_case=ontology&connection_id=device-1&connection_mode=local"));
  fireEvent.change(screen.getByLabelText("threads.model"), {
    target: { value: JSON.stringify(["local", "device-1", "anthropic", "exact-sdk-model"]) },
  });
  fireEvent.click(screen.getByRole("button", { name: "Run" }));
  expect(onGenerate).toHaveBeenCalledWith({ provider: "anthropic", model: "exact-sdk-model",
    connection_id: "device-1", connection_mode: "local" });
});
