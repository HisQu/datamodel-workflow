import { act, renderHook, waitFor } from "@testing-library/react";
import type { ApiClient } from "../api/client";
import type { ModelCatalogEntry, ModelCatalogResponse } from "../types/modelCatalog";
import { modelOptionKey } from "../types/modelCatalog";
import { useModelCatalog } from "./useModelCatalog";

const entry = (provider: ModelCatalogEntry["provider"]): ModelCatalogEntry => ({
  input_name: "shared-id",
  display_name: "Shared model",
  provider,
  provider_model_id: "shared-id",
  connection_id: "installation",
  context_window_tokens: null,
  max_output_tokens: null,
  supports_tools: null,
  capability_source: "unknown",
  is_available: null,
});

test("selects duplicate raw model IDs by provider and retains unknown limits", async () => {
  const openai = entry("openai");
  const kisski = entry("kisski");
  const response: ModelCatalogResponse = {
    success: true,
    default_model: "shared-id",
    default_provider: "kisski",
    models: [openai, kisski],
  };
  const api: ApiClient = {
    get: jest.fn().mockResolvedValue(response),
    post: jest.fn(),
    put: jest.fn(),
  };
  const { result } = renderHook(() => useModelCatalog({
    api,
    useCase: "ontology",
    noModelsError: "No models",
    loadFailedError: "Load failed",
  }));

  await act(async () => { await result.current.reload(); });
  expect(result.current.selectedEntry).toEqual(kisski);
  expect(result.current.selectedEntry?.context_window_tokens).toBeNull();
  expect(modelOptionKey(openai)).not.toBe(modelOptionKey(kisski));

  act(() => result.current.setSelectedModel(modelOptionKey(openai)));
  expect(result.current.selectedEntry).toEqual(openai);
  await act(async () => { await result.current.reload(); });
  await waitFor(() => expect(result.current.selectedEntry).toEqual(openai));

  act(() => result.current.setSelectedModel("missing"));
  expect(result.current.selectedEntry).toBeNull();
});

test("exact selected connection is requested while legacy remains installed", async () => {
  const installed = entry("openai");
  const first = { ...installed, connection_id: "personal-a", connection_label: "Research A" };
  const second = { ...installed, connection_id: "personal-b", connection_label: "Research B" };
  const get = jest.fn().mockImplementation(async (url: string) => ({ success: true,
    default_model: "shared-id", default_provider: "openai",
    models: url.includes("personal-b") ? [second] : [installed] }));
  const api: ApiClient = { get, post: jest.fn(), put: jest.fn() };
  const { result } = renderHook(() => useModelCatalog({ api, useCase: "ontology", connectionId: "personal-b",
    noModelsError: "No models", loadFailedError: "Load failed" }));
  await act(async () => { await result.current.reload(); });
  expect(get).toHaveBeenCalledWith("/api/models/catalog?use_case=ontology&connection_id=personal-b");
  expect(result.current.models).toEqual([second]);
  expect(new Set([installed, first, second].map(modelOptionKey)).size).toBe(3);
  act(() => result.current.setSelectedModel(modelOptionKey(second)));
  expect(result.current.selectedEntry).toEqual(second);
  await act(async () => { await result.current.reload(); });
  expect(result.current.selectedEntry).toEqual(second);
  const view = renderHook(() => useModelCatalog({ api, useCase: "ner", noModelsError: "No models",
    loadFailedError: "Load failed" }));
  await act(async () => { await view.result.current.reload(); });
  expect(get).toHaveBeenLastCalledWith("/api/models/catalog?use_case=ner&connection_id=installation");
  expect(view.result.current.models).toEqual([installed]);
});

test("owner change hides old personal models immediately and discards a late old-owner response", async () => {
  let finishOld!: (value: ModelCatalogResponse) => void;
  const oldResponse = new Promise<ModelCatalogResponse>(resolve => { finishOld = resolve; });
  const newEntry = { ...entry("openai"), connection_id: "owner-b-connection" };
  const oldEntry = { ...entry("openai"), connection_id: "owner-a-connection" };
  const get = jest.fn().mockReturnValueOnce(oldResponse).mockResolvedValue({ success: true, models: [newEntry] });
  const api: ApiClient = { get, post: jest.fn(), put: jest.fn() };
  const view = renderHook(({ ownerId, connectionId }) => useModelCatalog({ api, useCase: "ner", connectionId, ownerId,
    noModelsError: "No models", loadFailedError: "Load failed" }),
  { initialProps: { ownerId: "owner-a", connectionId: "owner-a-connection" } });
  await act(async () => { void view.result.current.reload(); });
  view.rerender({ ownerId: "owner-b", connectionId: "owner-b-connection" });
  expect(view.result.current.models).toEqual([]);
  await act(async () => { await view.result.current.reload(); });
  expect(view.result.current.models).toEqual([newEntry]);
  await act(async () => { finishOld({ success: true, models: [oldEntry] }); });
  expect(view.result.current.models).toEqual([newEntry]);
});

test("does not choose a paid provider when the server default pair is missing", async () => {
  const paid = entry("openai");
  const testMode = { ...entry("test"), input_name: "test", provider_model_id: "test" };
  const get = jest.fn().mockResolvedValue({
    success: true, default_model: "unknown", default_provider: "google",
    models: [paid, testMode],
  });
  const api: ApiClient = { get, post: jest.fn(), put: jest.fn() };
  const { result } = renderHook(() => useModelCatalog({
    api, useCase: "ner", noModelsError: "No models", loadFailedError: "Load failed",
  }));
  await act(async () => { await result.current.reload(); });
  expect(result.current.selectedEntry).toEqual(testMode);

  get.mockResolvedValue({ success: true, default_model: "unknown", models: [paid] });
  act(() => result.current.setSelectedModel(""));
  await act(async () => { await result.current.reload(); });
  expect(result.current.selectedEntry).toBeNull();
});

test("shows a sanitized unavailable-provider hint while keeping test mode usable", async () => {
  const testMode = { ...entry("test"), input_name: "test", provider_model_id: "test" };
  const api: ApiClient = {
    get: jest.fn().mockResolvedValue({
      success: true, default_model: "test", default_provider: "test",
      models: [testMode],
      provider_status: { google: { status: "unavailable", error: "SecretSdkError" } },
    }),
    post: jest.fn(),
    put: jest.fn(),
  };
  const { result } = renderHook(() => useModelCatalog({
    api, useCase: "ner", noModelsError: "No models", loadFailedError: "Load failed",
  }));
  await act(async () => { await result.current.reload(); });
  expect(result.current.selectedEntry).toEqual(testMode);
  expect(result.current.error).toBeNull();
  expect(result.current.unavailableProviders).toEqual(["google"]);
});

test("catalog request failure remains an error and clears an earlier provider warning", async () => {
  const testMode = { ...entry("test"), input_name: "test", provider_model_id: "test" };
  const get = jest.fn().mockResolvedValueOnce({ success: true, default_model: "test", default_provider: "test",
    models: [testMode], provider_status: { google: { status: "unavailable", error: "secret" } } })
    .mockRejectedValueOnce(new Error("catalog offline"));
  const api: ApiClient = { get, post: jest.fn(), put: jest.fn() };
  const { result } = renderHook(() => useModelCatalog({
    api, useCase: "ner", noModelsError: "No models", loadFailedError: "Load failed",
  }));
  await act(async () => { await result.current.reload(); });
  expect(result.current.unavailableProviders).toEqual(["google"]);
  await act(async () => { await result.current.reload(); });
  expect(result.current.error).toBe("catalog offline");
  expect(result.current.unavailableProviders).toEqual([]);
  expect(result.current.models).toEqual([]);
  expect(result.current.selectedEntry).toBeNull();
});

test("a disabled catalogue makes no request and immediately hides a former selection", async () => {
  const personal = { ...entry("openai"), connection_id: "mine" };
  const get = jest.fn().mockResolvedValue({ success: true, models: [personal] });
  const api: ApiClient = { get, post: jest.fn(), put: jest.fn() };
  const view = renderHook(({ enabled }) => useModelCatalog({ api, useCase: "ontology",
    connectionId: "mine", ownerId: "owner", enabled,
    noModelsError: "No models", loadFailedError: "Load failed" }),
  { initialProps: { enabled: false } });
  await act(async () => { await view.result.current.reload(); });
  expect(get).not.toHaveBeenCalled();
  view.rerender({ enabled: true });
  await act(async () => { await view.result.current.reload(); });
  act(() => view.result.current.setSelectedModel(modelOptionKey(personal)));
  expect(view.result.current.selectedEntry).toEqual(personal);
  view.rerender({ enabled: false });
  expect(view.result.current.selectedEntry).toBeNull();
  await act(async () => { await view.result.current.reload(); });
  expect(get).toHaveBeenCalledTimes(1);
});
