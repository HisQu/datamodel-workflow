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
  onDataUpdate?: () => Promise<void>;
}

interface GitHubTag {
  name: string;
  commit: string;
}

const SUPPORTED_MODELS = [
  "gpt-4o",
  "o3-mini",
  "gpt-5-mini",
  "gpt-5-nano",
  "gemini-2.5-flash",
  "gemini-2.5-pro",
];

const OntologyGenerationDialog: React.FC<OntologyGenerationDialogProps> = ({
  isOpen,
  onClose,
  regestId,
  currentAnnotationVersion,
  onGenerationSuccess,
  onDataUpdate,
}) => {
  const { fetchJSON } = useAuth();
  
  const [selectedModel, setSelectedModel] = useState(SUPPORTED_MODELS[0]);
  const [selectedOntologyVersion, setSelectedOntologyVersion] = useState("");
  const [userPrompt, setUserPrompt] = useState("");
  
  const [ontologyTags, setOntologyTags] = useState<GitHubTag[]>([]);
  const [tagsLoading, setTagsLoading] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [result, setResult] = useState<{ success: boolean; message: string } | null>(null);

  const [progress, setProgress] = useState(0);
  const [progressStep, setProgressStep] = useState("");
  const [sessionId, setSessionId] = useState<string>("");

  const [reviewDialogOpen, setReviewDialogOpen] = useState(false);
  const [generatedVersion, setGeneratedVersion] = useState<string>("");
  const [hasGeneratedOntology, setHasGeneratedOntology] = useState(false);

  // Load ontology tags (not annotation tags!)
  const loadOntologyTags = useCallback(async () => {
    try {
      setTagsLoading(true);
      const data = await fetchJSON(`${API_BASE}/api/github_ontology/tags`);
      if (data.success) {
        setOntologyTags(data.tags);
        // Auto-select first/latest version
        if (data.tags.length > 0) {
          setSelectedOntologyVersion(data.tags[0].name);
        }
      }
    } catch (err) {
      console.error("Error loading ontology tags:", err);
    } finally {
      setTagsLoading(false);
    }
  }, [fetchJSON]);

  useEffect(() => {
    if (isOpen) {
      loadOntologyTags();
    }
  }, [isOpen, loadOntologyTags]);

  // Cleanup function to delete orphaned ontology
  const cleanupOrphanedOntology = useCallback(async () => {
    if (hasGeneratedOntology && generatedVersion) {
      try {
        await fetchJSON(`${API_BASE}/api/ontology/reject`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            regest_id: regestId,
            version: generatedVersion,
          }),
        });
        console.log("Cleaned up orphaned ontology");
      } catch (err) {
        console.error("Failed to cleanup orphaned ontology:", err);
      }
    }
  }, [hasGeneratedOntology, generatedVersion, regestId, fetchJSON]);

  // Handle browser/tab close
  useEffect(() => {
    const handleBeforeUnload = (e: BeforeUnloadEvent) => {
      if (hasGeneratedOntology && reviewDialogOpen) {
        // Show browser warning
        e.preventDefault();
      }
    };

    window.addEventListener("beforeunload", handleBeforeUnload);
    return () => window.removeEventListener("beforeunload", handleBeforeUnload);
  }, [hasGeneratedOntology, reviewDialogOpen]);

  const handleGenerate = async () => {
    if (!currentAnnotationVersion) {
      setResult({
        success: false,
        message: "Keine Annotation-Version verfügbar. Bitte zuerst eine Annotation erstellen."
      });
      return;
    }

    try {
      setIsGenerating(true);
      setResult(null);
      setProgress(0);
      setProgressStep("Starting...");

      // Extract version number from tag (remove 'v' prefix)
      const ontologyVersionNumber = selectedOntologyVersion.startsWith('v') 
        ? selectedOntologyVersion.substring(1) 
        : selectedOntologyVersion;

      const requestBody = {
        regest_id: regestId,
        version: ontologyVersionNumber,
        annotation_version: currentAnnotationVersion,
        user_input: userPrompt,
      };

      console.log("Sending ontology generation request:", requestBody);

      const response = await fetchJSON(`${API_BASE}/api/ontology/generate_test`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(requestBody),
      });

      if (response.success && response.session_id) {
        setSessionId(response.session_id);

        // Poll for progress until complete
        const pollUntilComplete = (): Promise<any> => {
          return new Promise((resolve, reject) => {
            const poll = async () => {
              try {
                const progressResponse = await fetch(
                  `${API_BASE}/api/ontology/progress/${response.session_id}`
                ).then(res => res.json());

                console.log("Ontology progress response:", progressResponse);

                if (progressResponse.success) {
                  const newPercent = progressResponse.percent * 100;
                  const newStep = progressResponse.step || "Processing...";
                  console.log(`Updated: ${newStep} - ${Math.round(newPercent)}%`);

                  setProgress(newPercent);
                  setProgressStep(newStep);

                  // Check if complete
                  if (progressResponse.percent >= 1.0) {
                    console.log("Ontology generation complete");
                    resolve(progressResponse.result || { success: true });
                  } else {
                    // Continue polling
                    setTimeout(poll, 500);
                  }
                } else {
                  // Session not found - might have completed already, try once more
                  setTimeout(() => {
                    fetch(`${API_BASE}/api/ontology/progress/${response.session_id}`)
                      .then(res => res.json())
                      .then(finalResponse => {
                        if (finalResponse.success && finalResponse.percent >= 1.0) {
                          resolve(finalResponse.result || { success: true });
                        } else {
                          reject(new Error("Session lost or expired"));
                        }
                      })
                      .catch(reject);
                  }, 1000);
                }
              } catch (err) {
                console.error("Error polling ontology progress:", err);
                reject(err);
              }
            };
            
            // Start polling
            poll();
          });
        };

        // Wait for pipeline to complete
        const pipelineResult = await pollUntilComplete();

        if (pipelineResult.success) {
          setResult({
            success: true,
            message: pipelineResult.message || "Ontologie erfolgreich erstellt!",
          });

          const version = pipelineResult.data?.version || ontologyVersionNumber;
          setGeneratedVersion(version);
          setHasGeneratedOntology(true);
          setReviewDialogOpen(true);

          if (onGenerationSuccess) {
            onGenerationSuccess(pipelineResult.data, ontologyVersionNumber);
          }
        } else {
          setResult({
            success: false,
            message: pipelineResult.message || "Ontologie-Generierung fehlgeschlagen"
          });
        }
        
      } else {
        setResult({
          success: false,
          message: response.error || response.message || "Fehler beim Starten der Ontologie-Generierung"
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

  const handleReviewDialogRetry = () => {
    setHasGeneratedOntology(false);
    setGeneratedVersion("");
    setResult(null);
    setReviewDialogOpen(false);
    setIsGenerating(false);
  };

  const handleReviewDialogClose = async () => {
    // User closed without accepting --> cleanup orphan
    await cleanupOrphanedOntology();
    setHasGeneratedOntology(false);
    setGeneratedVersion("");
    setReviewDialogOpen(false);
  };

  const handleReviewDialogSuccess = () => {
    setHasGeneratedOntology(false);
    setGeneratedVersion("");
    setReviewDialogOpen(false);
    setResult(null);
    onClose();
    if (onDataUpdate) {
      onDataUpdate();
    }
  };

  const handleClose = async() => {
    if (hasGeneratedOntology && !reviewDialogOpen) {
      await cleanupOrphanedOntology();
    }
    setHasGeneratedOntology(false);
    setGeneratedVersion("");
    setResult(null);
    setUserPrompt("");
    setIsGenerating(false);
    onClose();
  };

  // reset on dialog close
  useEffect(() => {
    if (!isOpen) {
      setResult(null);
      setUserPrompt("");
    }
  }, [isOpen]);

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
            disabled={isGenerating}
            className={`rounded-md p-2 ${
              isGenerating
                ? 'text-gray-300 cursor-not-allowed'
                : 'text-gray-400 hover:text-gray-500'
            }`}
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

          {/* Validation Error */}
          {!currentAnnotationVersion && (
            <div className="bg-red-50 border border-red-200 rounded-md p-4">
              <p className="text-sm text-red-800 font-medium">
                Keine Annotation verfügbar
              </p>
              <p className="text-sm text-red-700 mt-1">
                Dieser Regest muss zuerst annotiert werden, bevor eine Ontologie generiert werden kann.
              </p>
            </div>
          )}

          {/* Regest ID Display */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Regest ID
            </label>
            <div className="px-3 py-2 border border-gray-300 rounded-md bg-gray-50 text-sm text-gray-900">
              {regestId}
            </div>
          </div>

          {/* Annotation Version Display (Read-only) */}
          {/* <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Annotation Version (basierend auf aktueller Ansicht)
            </label>
            <div className="px-3 py-2 border border-gray-300 rounded-md bg-gray-50 text-sm text-gray-900">
              {currentAnnotationVersion || "Keine Annotation verfügbar"}
            </div>
          </div> */}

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

          {/* Ontology Version Selection */}
          <div>
            <label htmlFor="ontology-version-select" className="block text-sm font-medium text-gray-700 mb-2">
              Ontologie Version <span className="text-red-500">*</span>
            </label>
            <div className="relative">
              <select
                id="ontology-version-select"
                value={selectedOntologyVersion}
                onChange={(e) => setSelectedOntologyVersion(e.target.value)}
                disabled={tagsLoading || ontologyTags.length === 0 || isGenerating || result?.success}
                className="block w-full rounded-md border-gray-300 py-2 pl-3 pr-10 text-sm focus:border-indigo-500 focus:ring-indigo-500 disabled:bg-gray-100 disabled:cursor-not-allowed"
              >
                <option value="">Wähle eine Version...</option>
                {ontologyTags.map((tag) => (
                  <option key={tag.name} value={tag.name}>
                    {tag.name.substring(1)}
                  </option>
                ))}
              </select>
            </div>
            {tagsLoading && (
              <p className="mt-1 text-xs text-gray-500">Lade Ontologie-Versionen...</p>
            )}
            <p className="mt-1 text-xs text-gray-500">
              Wählen Sie die Version der Ontologie-Richtlinien, die verwendet werden soll.
            </p>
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

          {/* Progress Bar */}
          {isGenerating && !result && (
            <div className="mt-4">
              <div className="flex justify-between items-center mb-2">
                <div className="flex items-center gap-2">
                  {/* Spinning Loading Circle */}
                  <svg
                    className="animate-spin h-4 w-4 text-blue-600"
                    xmlns="http://www.w3.org/2000/svg"
                    fill="none"
                    viewBox="0 0 24 24"
                  >
                    <circle
                      className="opacity-25"
                      cx="12"
                      cy="12"
                      r="10"
                      stroke="currentColor"
                      strokeWidth="4"
                    />
                    <path
                      className="opacity-75"
                      fill="currentColor"
                      d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
                    />
                  </svg>
                  <span className="text-sm font-medium text-gray-700">
                    {progressStep || "Starting..."}
                  </span>
                </div>
                <span className="text-sm font-medium text-gray-700">{Math.round(progress)}%</span>
              </div>
              <div className="w-full bg-gray-200 rounded-full h-2">
                <div
                  className="bg-blue-600 h-2 rounded-full transition-all duration-300"
                  style={{ width: `${progress}%` }}
                />
              </div>
            </div>
          )}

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
              disabled={isGenerating || !currentAnnotationVersion || !selectedOntologyVersion || !userPrompt.trim() || tagsLoading}
              className={`rounded-md px-4 py-2 text-sm font-medium text-white ${
                isGenerating || !currentAnnotationVersion || !selectedOntologyVersion || !userPrompt.trim() || tagsLoading
                  ? 'bg-gray-400 cursor-not-allowed'
                  : 'bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2'
              }`}
            >
              {isGenerating ? 'Generiere...' : 'Ontologie generieren'}
            </button>
          )}
        </div>
      </div>
      {/* Review Dialog */}
      <OntologyReviewDialog
        isOpen={reviewDialogOpen}
        onClose={handleReviewDialogClose}
        regestId={regestId}
        version={generatedVersion}
        annotationVersion={currentAnnotationVersion || ""}
        onRetry={handleReviewDialogRetry}
        onSuccess={handleReviewDialogSuccess}
      />
    </div>
  );
};

export default OntologyGenerationDialog;