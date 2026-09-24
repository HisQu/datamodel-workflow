import { act, renderHook, waitFor } from "@testing-library/react";
import type { ApiClient } from "../api/client";
import type { ModelCatalogEntry, ModelCatalogResponse } from "../types/modelCatalog";
import { modelOptionKey } from "../types/modelCatalog";
import { useModelCatalog } from "./useModelCatalog";

const entry = (provider: string): ModelCatalogEntry => ({
  input_name: "shared-id",
  display_name: "Shared model",
  provider,
  provider_model_id: "shared-id",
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
});
