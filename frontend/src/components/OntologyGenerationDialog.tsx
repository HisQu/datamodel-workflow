import React, { useState, useEffect, useCallback } from "react";
import { XMarkIcon } from "@heroicons/react/24/outline";
import { useAuth } from "../auth/AuthContext";
import OntologyReviewDialog from "./OntologyReviewDialog";

const API_BASE = window.location.hostname === "localhost" ? "http://localhost:8000" : "";

interface OntologyGenerationDialogProps {
  isOpen: boolean;
  onClose: () => void;
  regestId: string;
  currentAnnotationVersion?: string;
  onGenerationSuccess?: (data: any, version: string) => void;
}

interface GitHubTag {
  name: string;
  commit: string;
}

const SUPPORTED_MODELS = [
  "gpt-4o-2024-08-06",
  "gpt-4o",
  "o3-mini",
  "gemini-2.5-flash",
  "gemini-2.5-pro",
];

const OntologyGenerationDialog: React.FC<OntologyGenerationDialogProps> = ({
  isOpen,
  onClose,
  regestId,
  currentAnnotationVersion,
  onGenerationSuccess,
}) => {
  const { fetchJSON } = useAuth();
  
  const [selectedModel, setSelectedModel] = useState(SUPPORTED_MODELS[0]);
  const [selectedAnnotationVersion, setSelectedAnnotationVersion] = useState("");
  const [userPrompt, setUserPrompt] = useState("");
  
  const [annotationTags, setAnnotationTags] = useState<GitHubTag[]>([]);
  const [tagsLoading, setTagsLoading] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [result, setResult] = useState<{ success: boolean; message: string } | null>(null);

  // Set default annotation version when tags are loaded
  useEffect(() => {
    if (annotationTags.length > 0 && !selectedAnnotationVersion) {
      if (currentAnnotationVersion) {
        const matchingTag = annotationTags.find(tag => tag.name === `v${currentAnnotationVersion}`);
        setSelectedAnnotationVersion(matchingTag ? matchingTag.name : annotationTags[0].name);
      } else {
        setSelectedAnnotationVersion(annotationTags[0].name);
      }
    }
  }, [annotationTags, currentAnnotationVersion, selectedAnnotationVersion]);

  const loadAnnotationTags = useCallback(async () => {
    try {
      setTagsLoading(true);
      const data = await fetchJSON(`${API_BASE}/api/github_annotation/tags`);
      if (data.success) {
        setAnnotationTags(data.tags);
      }
    } catch (err) {
      console.error("Error loading annotation tags:", err);
    } finally {
      setTagsLoading(false);
    }
  }, [fetchJSON]);

  useEffect(() => {
    if (isOpen) {
      loadAnnotationTags();
    }
  }, [isOpen, loadAnnotationTags]);

  const handleGenerate = async () => {
    try {
      setIsGenerating(true);
      setResult(null);

      // Extract version number from tag (remove 'v' prefix)
      const versionNumber = selectedAnnotationVersion.startsWith('v') 
        ? selectedAnnotationVersion.substring(1) 
        : selectedAnnotationVersion;

      const requestBody = {
        regest_id: regestId,
        version: versionNumber,
        user_input: userPrompt,
      };

      console.log("Sending ontology generation request:", requestBody);

      // TODO: convert back to actual endpoint 
      const response = await fetchJSON(`${API_BASE}/api/ontology/generate`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(requestBody),
      });

      if (response.success) {
        setResult({
            success: true,
            message: "Ontologie erfolgreich erstellt!",
        })

        if (onGenerationSuccess) {
            onGenerationSuccess(response.data, versionNumber);
        }
        
        // Auto-close after success
        setTimeout(() => {
          onClose();
        }, 1000);
      } else {
        setResult({
          success: false,
          message: response.error || "Fehler bei der Ontologie-Generierung"
        });
      }

    } catch (err) {
      console.error("Error generating ontology:", err);
      setResult({
        success: false,
        message: err instanceof Error ? err.message : "Ein Fehler ist aufgetreten"
      });
    } finally {
      setIsGenerating(false);
    }
  };

  const handleClose = () => {
    setResult(null);
    setUserPrompt("");
    onClose();
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
      <div className="w-full max-w-2xl max-h-[90vh] flex flex-col rounded-lg bg-white shadow-lg">
        {/* Dialog Header */}
        <div className="flex items-center justify-between border-b border-gray-200 px-6 py-4">
          <h2 className="text-lg font-semibold text-gray-800">
            Ontologie Generierung
          </h2>
          <button
            onClick={handleClose}
            className="rounded-md p-2 text-gray-400 hover:text-gray-500"
          >
            <XMarkIcon className="h-6 w-6" />
          </button>
        </div>

        {/* Dialog Content */}
        <div className="flex-1 overflow-y-auto px-6 py-4 space-y-6">
          {/* Explanation */}
          <div className="bg-blue-50 border border-blue-200 rounded-md p-4">
            <p className="text-sm text-blue-800">
              Generieren Sie eine Ontologie basierend auf den Regest-Daten und Ihren Anforderungen. 
              Beschreiben Sie, welche Aspekte die Ontologie abdecken soll.
            </p>
          </div>

          {/* Regest ID Display */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Regest ID
            </label>
            <div className="px-3 py-2 border border-gray-300 rounded-md bg-gray-50 text-sm text-gray-900">
              {regestId}
            </div>
          </div>

          {/* Model Selection */}
          <div>
            <label htmlFor="model-select" className="block text-sm font-medium text-gray-700 mb-2">
              Model
            </label>
            <div className="relative">
              <select
                id="model-select"
                value={selectedModel}
                onChange={(e) => setSelectedModel(e.target.value)}
                disabled={isGenerating || result?.success}
                className="block w-full rounded-md border-gray-300 py-2 pl-3 pr-10 text-sm focus:border-indigo-500 focus:ring-indigo-500 disabled:bg-gray-100 disabled:cursor-not-allowed"
              >
                {SUPPORTED_MODELS.map((model) => (
                  <option key={model} value={model}>
                    {model}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Annotation Version Selection */}
          <div>
            <label htmlFor="annotation-version-select" className="block text-sm font-medium text-gray-700 mb-2">
              Annotation Version
            </label>
            <div className="relative">
              <select
                id="annotation-version-select"
                value={selectedAnnotationVersion}
                onChange={(e) => setSelectedAnnotationVersion(e.target.value)}
                disabled={tagsLoading || annotationTags.length === 0 || isGenerating || result?.success}
                className="block w-full rounded-md border-gray-300 py-2 pl-3 pr-10 text-sm focus:border-indigo-500 focus:ring-indigo-500 disabled:bg-gray-100 disabled:cursor-not-allowed"
              >
                <option value="">Wähle eine Version...</option>
                {annotationTags.map((tag) => (
                  <option key={tag.name} value={tag.name}>
                    {tag.name.substring(1)}
                  </option>
                ))}
              </select>
            </div>
            {tagsLoading && (
              <p className="mt-1 text-xs text-gray-500">Lade Versionen...</p>
            )}
          </div>

          {/* User Prompt */}
          <div>
            <label htmlFor="user-prompt" className="block text-sm font-medium text-gray-700 mb-2">
              Ihre Anforderungen <span className="text-red-500">*</span>
            </label>
            <textarea
              id="user-prompt"
              value={userPrompt}
              onChange={(e) => setUserPrompt(e.target.value)}
              disabled={isGenerating || result?.success}
              placeholder="Beschreiben Sie, welche Aspekte die Ontologie modellieren soll..."
              rows={6}
              className="block w-full rounded-md border-gray-300 py-2 px-3 text-sm focus:border-indigo-500 focus:ring-indigo-500 disabled:bg-gray-100 disabled:cursor-not-allowed"
            />
            <p className="mt-1 text-xs text-gray-500">
              Geben Sie Details an, welche Entitäten, Beziehungen oder Konzepte modelliert werden sollen.
            </p>
          </div>

          {/* Result Display */}
          {result && (
            <div className={`p-4 rounded-md ${result.success ? 'bg-green-50 border border-green-200' : 'bg-red-50 border border-red-200'}`}>
              <p className={`text-sm font-medium ${result.success ? 'text-green-800' : 'text-red-800'}`}>
                {result.success ? 'Erfolg!' : 'Fehler!'}
              </p>
              <p className={`mt-1 text-sm ${result.success ? 'text-green-700' : 'text-red-700'}`}>
                {result.message}
              </p>
            </div>
          )}
        </div>

        {/* Dialog Footer */}
        <div className="flex justify-end space-x-3 border-t border-gray-200 px-6 py-4">
          <button
            onClick={handleClose}
            disabled={isGenerating}
            className={`rounded-md border border-gray-300 px-4 py-2 text-sm font-medium ${
              isGenerating
                ? 'text-gray-400 bg-gray-100 cursor-not-allowed'
                : 'text-gray-700 bg-white hover:bg-gray-50'
            }`}
          >
            {result ? 'Schließen' : 'Abbrechen'}
          </button>
          {!result && (
            <button
              onClick={handleGenerate}
              disabled={isGenerating || !selectedAnnotationVersion || !userPrompt.trim() || tagsLoading}
              className={`rounded-md px-4 py-2 text-sm font-medium text-white ${
                isGenerating || !selectedAnnotationVersion || !userPrompt.trim() || tagsLoading
                  ? 'bg-gray-400 cursor-not-allowed'
                  : 'bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2'
              }`}
            >
              {isGenerating ? 'Generiere...' : 'Ontologie generieren'}
            </button>
          )}
        </div>
      </div>
    </div>
  );
};

export default OntologyGenerationDialog;