import { act, cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, expect, test, vi } from "vitest";
import type { components } from "../api/schema.generated";
import { setUiLanguage } from "../i18n";
import OntologyPane from "./OntologyPane";

const mocks = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>("../api/client");
  return { ...actual, api: { ...actual.api, GET: mocks.get } };
});

afterEach(async () => { cleanup(); await setUiLanguage("en"); });

test("OntologyPane uses shared translated viewer controls for its exact loaded snapshot", async () => {
  const preview: components["schemas"]["CorePreviewEnabled"] = {
    success: true, enabled: true, closure_sha256: "f".repeat(64), freshness: "historical", modules: [],
    selected: {
      module_id: "combined", raw_ttl: "", model: {
        source: { branch: "fixture", version: "1", ttlSha256: "fixture", classification: "explicit_normalized", warnings: [] },
        entitiesByType: { classes: [], objectProperties: [], dataProperties: [], annotationProperties: [] },
      },
    },
  };
  mocks.get.mockResolvedValue({ data: preview, response: new Response(null, { status: 200 }) });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><OntologyPane projectId="fixture" closure={preview.closure_sha256} onTerm={vi.fn()} /></QueryClientProvider>);
  expect(await screen.findByRole("button", { name: "Structured" })).toBeVisible();
  expect(screen.getByRole("combobox", { name: "Module" })).toBeVisible();
  await act(async () => { await setUiLanguage("de"); });
  expect(screen.getByRole("button", { name: "Strukturiert" })).toBeVisible();
  expect(screen.getByRole("combobox", { name: "Modul" })).toBeVisible();
  expect(mocks.get).toHaveBeenCalledOnce();
  client.clear();
});
