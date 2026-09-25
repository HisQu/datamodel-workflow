import { useCallback, useEffect, useRef, useState } from "react";
import type { Dispatch, SetStateAction } from "react";
import { ApiClient } from "../api/client";
import { ModelCatalogEntry, ModelCatalogResponse, modelOptionKey } from "../types/modelCatalog";

export type ModelUseCase = "ner" | "ontology" | "general";

interface UseModelCatalogOptions {
  api: ApiClient;
  useCase: ModelUseCase;
  noModelsError: string;
  loadFailedError: string;
  fallbackDefaultModel?: string;
  connectionId?: string;
  connectionMode?: "api" | "local";
  enabled?: boolean;
  ownerId?: string | null;
}

interface UseModelCatalogResult {
  models: ModelCatalogEntry[];
  selectedModel: string;
  selectedEntry: ModelCatalogEntry | null;
  setSelectedModel: Dispatch<SetStateAction<string>>;
  defaultModel: string;
  loading: boolean;
  error: string | null;
  unavailableProviders: string[];
  reload: () => Promise<void>;
}

export function useModelCatalog({
  api,
  useCase,
  noModelsError,
  loadFailedError,
  fallbackDefaultModel = "",
  connectionId = "installation",
  connectionMode = "api",
  enabled = true,
  ownerId = null,
}: UseModelCatalogOptions): UseModelCatalogResult {
  const [models, setModels] = useState<ModelCatalogEntry[]>([]);
  const [loadedContext, setLoadedContext] = useState("");
  const [selectedModel, setSelectedModel] = useState("");
  const [defaultModel, setDefaultModel] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [unavailableProviders, setUnavailableProviders] = useState<string[]>([]);
  const noModelsErrorRef = useRef(noModelsError);
  const loadFailedErrorRef = useRef(loadFailedError);
  const requestSerial = useRef(0);
  const context = JSON.stringify([ownerId, connectionId, connectionMode, useCase, enabled]);

  useEffect(() => {
    noModelsErrorRef.current = noModelsError;
  }, [noModelsError]);

  useEffect(() => {
    loadFailedErrorRef.current = loadFailedError;
  }, [loadFailedError]);

  useEffect(() => {
    requestSerial.current += 1;
    setModels([]); setSelectedModel(""); setLoadedContext("");
    setError(null); setUnavailableProviders([]);
  }, [context]);

  const reload = useCallback(async () => {
    const serial = ++requestSerial.current;
    if (!enabled) {
      setModels([]); setSelectedModel(""); setLoadedContext("");
      setDefaultModel(""); setError(null); setUnavailableProviders([]); setLoading(false);
      return;
    }
    try {
      setLoading(true);
      setError(null);
      setUnavailableProviders([]);

      const response = await api.get<ModelCatalogResponse>(
        `/api/models/catalog?use_case=${encodeURIComponent(useCase)}&connection_id=${encodeURIComponent(connectionId)}` +
        (connectionMode === "local" ? "&connection_mode=local" : "")
      );
      if (serial !== requestSerial.current) return;
      const received = Array.isArray(response?.models) ? response.models : [];
      const nextModels = received.filter(item => item.connection_id === connectionId &&
        (connectionMode === "local" ? item.connection_mode === "local" : item.connection_mode !== "local"));
      const requestedDefault = String(
        response?.default_model || fallbackDefaultModel
      ).trim();
      const requestedProvider = String(response?.default_provider || "").trim();

      setModels(nextModels);
      setLoadedContext(context);
      setDefaultModel(requestedDefault);

      if (nextModels.length === 0) {
        setError(noModelsErrorRef.current);
        return;
      }

      setUnavailableProviders(Object.entries(response?.provider_status ?? {})
        .filter(([, state]) => state?.status === "unavailable")
        .map(([provider]) => provider));

      setSelectedModel((previousValue) => {
        if (nextModels.some((item) => modelOptionKey(item) === previousValue)) {
          return previousValue;
        }
        const defaultEntry = nextModels.find((item) =>
          item.provider_model_id === requestedDefault &&
          item.provider === requestedProvider && item.connection_id === "installation"
        );
        if (defaultEntry) {
          return modelOptionKey(defaultEntry);
        }
        const testEntry = nextModels.find((item) =>
          item.provider === "test" && item.provider_model_id === "test" && item.connection_id === "installation"
        );
        return testEntry ? modelOptionKey(testEntry) : "";
      });
    } catch (err) {
      if (serial === requestSerial.current) {
        setModels([]); setSelectedModel(""); setLoadedContext("");
        setError(err instanceof Error ? err.message : loadFailedErrorRef.current);
      }
    } finally {
      if (serial === requestSerial.current) setLoading(false);
    }
  }, [api, connectionId, connectionMode, context, enabled, fallbackDefaultModel, useCase]);

  const visibleModels = loadedContext === context ? models : [];
  const visibleSelection = loadedContext === context ? selectedModel : "";

  return {
    models: visibleModels,
    selectedModel: visibleSelection,
    selectedEntry: visibleModels.find((item) => modelOptionKey(item) === visibleSelection) ?? null,
    setSelectedModel,
    defaultModel,
    loading,
    error,
    unavailableProviders,
    reload,
  };
}
