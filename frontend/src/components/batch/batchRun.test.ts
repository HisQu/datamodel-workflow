import type { ApiClient } from "../../api/client";
import { runBatchE2E, validateBatchRun } from "./batchRun";

const t = (key: string) => key;

test("batch rejects a raw model without its provider", () => {
  expect(validateBatchRun({
    ids: ["1234"],
    annotationModel: "shared-id",
    annotationProvider: "",
    ontologyModel: "shared-id",
    ontologyProvider: "google",
    annotationGuidelineVersion: "1.0.0",
    ontologyRecordVersion: "1.0.0",
    ontologyContextVersion: "1.0.0",
    ontologyMinExampleVersion: "1.0.0",
    ontologyUserInput: "Create ontology",
    annotationTopN: 5,
    annotationExampleLimit: 10,
    parallelWorkers: 1,
    startDelayMs: 0,
    t,
  })).toBe("batch.validation.annotationModelRequired");
});

test("batch sends each selected provider with the unchanged raw model ID", async () => {
  const post = jest.fn().mockResolvedValue({ success: true, session_id: "session" });
  const get = jest.fn().mockResolvedValue({
    success: true,
    step: "complete",
    percent: 1,
    result: { success: true },
  });
  const api: ApiClient = { post, get, put: jest.fn() };
  await runBatchE2E({
    api,
    t,
    localizeBackendMessage: () => null,
    parsedIds: ["1234"],
    workers: 1,
    startDelayMs: 0,
    annotationModel: "shared-id",
    annotationProvider: "kisski",
    annotationGuidelineVersion: "1.0.0",
    annotationMinVersion: "1.0.0",
    annotationTopN: 5,
    annotationExampleLimit: 10,
    ontologyRecordVersion: "1.0.0",
    ontologyContextVersion: "1.0.0",
    ontologyUserInput: "Create ontology",
    ontologyMinExampleVersion: "1.0.0",
    ontologyModel: "shared-id",
    ontologyProvider: "google",
    ontologyContextMode: "rag",
    useOnlyExistingTerms: false,
    allowTextInterpretation: false,
    includeAnnotations: true,
    persistDebugOutput: false,
    existingDataPolicy: "reuse",
    branch: "main",
    setActiveRegestIds: jest.fn(),
    setRunResults: jest.fn(),
  });
  expect(post).toHaveBeenCalledWith("/api/workflow/e2e/run/start", expect.objectContaining({
    annotation: expect.objectContaining({ provider: "kisski", model: "shared-id" }),
    ontology: expect.objectContaining({ provider: "google", model_name: "shared-id" }),
  }));
});
