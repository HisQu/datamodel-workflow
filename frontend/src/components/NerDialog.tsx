import React, { useState, useEffect, useCallback } from "react";
import { XMarkIcon } from "@heroicons/react/24/outline";
import { useAuth } from "../auth/AuthContext";
import AnnotationReviewDialog from "./AnnotationReviewDialog";

const API_BASE = window.location.hostname === "localhost" ? "http://localhost:8000" : "";

interface NERGenerationDialogProps {
  isOpen: boolean;
  onClose: () => void;
  regestId: string;
  currentGuidelineVersion?: string;
  headerText?: string;
  subentryTexts?: Record<string, string>;
}

interface GitHubTag {
  name: string;
  commit: string;
}

const SUPPORTED_MODELS = [
  // OpenAI models
  "o3-mini-2025-01-31",
  "gpt-4o-2024-08-06", 
  "gpt-4.1-2025-04-14",
  "4.1-nano-latest",
  "o3-mini",
  "o3-mini-latest", 
  "gpt-4o",
  "gpt-4.1",
  "4.1-nano",
  // Gemini models
  "gemini-2.5-flash-preview-05-20",
  "gemini-2.5-pro-preview-05-06",
  "gemini-2.5-flash",
  "gemini-2.5-pro",
  "gemini-2.5"
];

const NERGenerationDialog: React.FC<NERGenerationDialogProps> = ({
  isOpen,
  onClose,
  regestId,
  currentGuidelineVersion,
  headerText,
  subentryTexts
}) => {
  const { fetchJSON } = useAuth();
  
  const [selectedModel, setSelectedModel] = useState(SUPPORTED_MODELS[0]);
  const [selectedGuidelineVersion, setSelectedGuidelineVersion] = useState("");
  const [minVersion, setMinVersion] = useState("");
  const [topN, setTopN] = useState(5);
  const [exampleLimit, setExampleLimit] = useState(10);
  
  const [tags, setTags] = useState<GitHubTag[]>([]);
  const [tagsLoading, setTagsLoading] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [result, setResult] = useState<{ success: boolean; message: string } | null>(null);

  const [reviewDialogOpen, setReviewDialogOpen] = useState(false);
  const [generatedVersion, setGeneratedVersion] = useState<string>("");


  // Set default guideline version when tags are loaded
  useEffect(() => {
    if (tags.length > 0 && !selectedGuidelineVersion) {
      if (currentGuidelineVersion) {
        const matchingTag = tags.find(tag => tag.name === `v${currentGuidelineVersion}`);
        setSelectedGuidelineVersion(matchingTag ? matchingTag.name : tags[0].name);
      } else {
        setSelectedGuidelineVersion(tags[0].name);
      }
    }
  }, [tags, currentGuidelineVersion, selectedGuidelineVersion]);

  const loadGitHubTags = useCallback(async () => {
    try {
      setTagsLoading(true);
      const data = await fetchJSON(`${API_BASE}/api/github_annotation/tags`);
      if (data.success) {
        setTags(data.tags);
      }
    } catch (err) {
      console.error("Error loading GitHub tags:", err);
    } finally {
      setTagsLoading(false);
    }
  }, [fetchJSON]);

  useEffect(() => {
    if (isOpen) {
      loadGitHubTags();
    }
  }, [isOpen, loadGitHubTags]);

  const handleGenerate = async () => {
    try {
      setIsGenerating(true);
      setResult(null);

      // Extract version number from tag (remove 'v' prefix)
      const versionNumber = selectedGuidelineVersion.startsWith('v') 
        ? selectedGuidelineVersion.substring(1) 
        : selectedGuidelineVersion;

      const requestBody = {
        model: selectedModel,
        guideline_version: versionNumber,
        regest_ids: [regestId],
        min_version: minVersion || undefined,
        top_n: topN,
        example_limit: exampleLimit
      };

      console.log("Sending NER request:", requestBody);

      const response = await fetchJSON(`${API_BASE}/api/ner/generate`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(requestBody),
      });

      if (response.success) {
        if (response.processed_count && response.processed_count > 0){
          setResult({
          success: true,
          message: response.message || "Annotation generation completed successfully!"
          });
          // Store the version for the review dialog
          setGeneratedVersion(versionNumber);
          setTimeout(() => {
            setReviewDialogOpen(true);
          }, 1000);
        }
        else {
          // no new annotations --> dont open review dialog since
          //  that would allow to edit already existing annotations
          setResult({
            success: true,
            message: "Annotations for this Version already exist; No new annotations were generated."
          }); 
        }
        
      } else {
        setResult({
          success: false,
          message: response.message || "Failed to generate annotations"
        });
      }

    } catch (err) {
      console.error("Error generating annotations:", err);
      setResult({
        success: false,
        message: err instanceof Error ? err.message : "An error occurred while generating annotations"
      });
    } finally {
      setIsGenerating(false);
    }
  };

  const handleReviewDialogClose = () => {
    setReviewDialogOpen(false);
  };

  const handleReviewDialogRetry = () => {
    // Reset form to allow another generation attempt
    setResult(null);
    setReviewDialogOpen(false);
    setIsGenerating(false);
  };

  const handleReviewDialogSuccess = () => {
    // Close the review dialog
    setReviewDialogOpen(false);
    // Close the generation dialog
    setResult(null);
    onClose();
    // Reload window to update drawer
    setTimeout(() => {
      window.location.reload();
    }, 500);
  };

  const handleClose = () => {
    setResult(null);
    onClose();
  };

  if (!isOpen) return null;

  return (
    <>
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
        <div className="w-full max-w-2xl max-h-[90vh] flex flex-col rounded-lg bg-white shadow-lg">
          {/* Dialog Header */}
          <div className="flex items-center justify-between border-b border-gray-200 px-6 py-4">
            <h2 className="text-lg font-semibold text-gray-800">
              NER Annotationsgenerierung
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

            {/* Guideline Version Selection */}
            <div>
              <label htmlFor="guideline-select" className="block text-sm font-medium text-gray-700 mb-2">
                Guideline Version
              </label>
              <div className="relative">
                <select
                  id="guideline-select"
                  value={selectedGuidelineVersion}
                  onChange={(e) => setSelectedGuidelineVersion(e.target.value)}
                  disabled={tagsLoading || tags.length === 0 || isGenerating || result?.success}
                  className="block w-full rounded-md border-gray-300 py-2 pl-3 pr-10 text-sm focus:border-indigo-500 focus:ring-indigo-500 disabled:bg-gray-100 disabled:cursor-not-allowed"
                >
                  <option value="">Wähle eine Version...</option>
                  {tags.map((tag) => (
                    <option key={tag.name} value={tag.name}>
                      {tag.name.substring(1)}
                    </option>
                  ))}
                </select>
              </div>
              {tagsLoading && (
                <p className="mt-1 text-xs text-gray-500">Loading versions...</p>
              )}
            </div>

            {/* Advanced Settings */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label htmlFor="min-version" className="block text-sm font-medium text-gray-700 mb-1">
                  Min Version (Optional)
                </label>
                <input
                  id="min-version"
                  type="text"
                  value={minVersion}
                  onChange={(e) => setMinVersion(e.target.value)}
                  disabled={isGenerating || result?.success}
                  placeholder="e.g., 0.10.0"
                  className="block w-full rounded-md border-gray-300 py-2 px-3 text-sm focus:border-indigo-500 focus:ring-indigo-500 disabled:bg-gray-100 disabled:cursor-not-allowed"
                />
              </div>

              <div>
                <label htmlFor="top-n" className="block text-sm font-medium text-gray-700 mb-1">
                  Top N Beispiele
                </label>
                <input
                  id="top-n"
                  type="number"
                  min="1"
                  max="20"
                  value={topN}
                  onChange={(e) => setTopN(parseInt(e.target.value) || 5)}
                  disabled={isGenerating || result?.success}
                  className="block w-full rounded-md border-gray-300 py-2 px-3 text-sm focus:border-indigo-500 focus:ring-indigo-500 disabled:bg-gray-100 disabled:cursor-not-allowed"
                />
              </div>

              <div>
                <label htmlFor="example-limit" className="block text-sm font-medium text-gray-700 mb-1">
                  Beispiel Limit
                </label>
                <input
                  id="example-limit"
                  type="number"
                  min="1"
                  max="100"
                  value={exampleLimit}
                  onChange={(e) => setExampleLimit(parseInt(e.target.value) || 10)}
                  disabled={isGenerating || result?.success}
                  className="block w-full rounded-md border-gray-300 py-2 px-3 text-sm focus:border-indigo-500 focus:ring-indigo-500 disabled:bg-gray-100 disabled:cursor-not-allowed"
                />
              </div>
            </div>

            {/* Result Display */}
            {result && (
              <div className={`p-4 rounded-md ${result.success ? 'bg-green-50 border border-green-200' : 'bg-red-50 border border-red-200'}`}>
                <p className={`text-sm font-medium ${result.success ? 'text-green-800' : 'text-red-800'}`}>
                  {result.success ? 'Success!' : 'Error!'}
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
                disabled={isGenerating || !selectedGuidelineVersion || tagsLoading}
                className={`rounded-md px-4 py-2 text-sm font-medium text-white ${
                  isGenerating || !selectedGuidelineVersion || tagsLoading
                    ? 'bg-gray-400 cursor-not-allowed'
                    : 'bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2'
                }`}
              >
                {isGenerating ? 'Erzeuge...' : 'Erzeuge Annotationen'}
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Review Dialog */}
      <AnnotationReviewDialog
        isOpen={reviewDialogOpen}
        onClose={handleReviewDialogClose}
        regestId={regestId}
        guideline_version={generatedVersion}
        onRetry={handleReviewDialogRetry}
        onSuccess={handleReviewDialogSuccess}
        headerText={headerText}
        subentryTexts={subentryTexts}
      />
    </>
  );
};

export default NERGenerationDialog;