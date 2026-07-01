import { useCallback, useState } from "react";
import { ContextMode, ContextModeCapabilities } from "../types/ontologyContracts";

export interface OntologyGenerationResultState {
  success: boolean;
  message: string;
}

interface UseOntologyGenerationStateOptions {
  defaultPrompt: string;
}

export function useOntologyGenerationState({
  defaultPrompt,
}: UseOntologyGenerationStateOptions) {
  const [userPrompt, setUserPrompt] = useState(defaultPrompt);
  const [isGenerating, setIsGenerating] = useState(false);
  const [result, setResult] = useState<OntologyGenerationResultState | null>(null);
  const [progress, setProgress] = useState(0);
  const [progressStep, setProgressStep] = useState("");
  const [minExampleVersion, setMinExampleVersion] = useState("");
  const [isMinExampleVersionDirty, setIsMinExampleVersionDirty] = useState(false);
  const [contextMode, setContextMode] = useState<ContextMode>("full_ontology");
  const [contextCapabilities, setContextCapabilities] =
    useState<ContextModeCapabilities | null>(null);
  const [contextCapabilitiesLoading, setContextCapabilitiesLoading] = useState(false);
  const [contextCapabilitiesError, setContextCapabilitiesError] = useState<string | null>(null);
  const [useOnlyExistingOntologyTerms, setUseOnlyExistingOntologyTerms] =
    useState(true);
  const [allowTextInterpretation, setAllowTextInterpretation] = useState(false);
  const [includeAnnotations, setIncludeAnnotations] = useState(true);

  const resetGenerationState = useCallback(
    (latestOntologyVersion = "") => {
      setResult(null);
      setUserPrompt(defaultPrompt);
      setIsMinExampleVersionDirty(false);
      setMinExampleVersion(latestOntologyVersion || "");
      setContextMode("full_ontology");
      setUseOnlyExistingOntologyTerms(true);
      setAllowTextInterpretation(false);
      setIncludeAnnotations(true);
      setContextCapabilities(null);
      setContextCapabilitiesError(null);
      setProgress(0);
      setProgressStep("");
      setIsGenerating(false);
    },
    [defaultPrompt]
  );

  return {
    userPrompt,
    setUserPrompt,
    isGenerating,
    setIsGenerating,
    result,
    setResult,
    progress,
    setProgress,
    progressStep,
    setProgressStep,
    minExampleVersion,
    setMinExampleVersion,
    isMinExampleVersionDirty,
    setIsMinExampleVersionDirty,
    contextMode,
    setContextMode,
    contextCapabilities,
    setContextCapabilities,
    contextCapabilitiesLoading,
    setContextCapabilitiesLoading,
    contextCapabilitiesError,
    setContextCapabilitiesError,
    useOnlyExistingOntologyTerms,
    setUseOnlyExistingOntologyTerms,
    allowTextInterpretation,
    setAllowTextInterpretation,
    includeAnnotations,
    setIncludeAnnotations,
    resetGenerationState,
  };
}

