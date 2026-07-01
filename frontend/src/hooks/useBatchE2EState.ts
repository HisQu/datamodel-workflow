import { useCallback, useState } from "react";

export type ContextMode = "rag" | "full_ontology";
export type RunStatus = "running" | "success" | "error" | "skipped";
export type ExistingDataPolicy = "reuse" | "recreate";

export type RunPhase = "annotation" | "ontology" | null;

export interface RunResultItem {
  order: number;
  regestId: string;
  version: string;
  status: RunStatus;
  message: string;
  startedAt: string;
  finishedAt: string;
  durationSeconds: number;
  activePhase?: RunPhase;
  activePhasePercent?: number;
  activePhaseStep?: string;
}

interface UseBatchE2EStateOptions {
  defaultPrompt: string;
  fallbackWarningThreshold: number;
  fallbackEstimatedMinutesPerRegest: number;
}

export function useBatchE2EState({
  defaultPrompt,
  fallbackWarningThreshold,
  fallbackEstimatedMinutesPerRegest,
}: UseBatchE2EStateOptions) {
  const [idsInput, setIdsInput] = useState("");
  const [includeAnnotations, setIncludeAnnotations] = useState(true);
  const [useOnlyExistingTerms, setUseOnlyExistingTerms] = useState(false);
  const [allowTextInterpretation, setAllowTextInterpretation] = useState(false);
  const [persistDebugOutput, setPersistDebugOutput] = useState(false);
  const [recreateExistingData, setRecreateExistingData] = useState(false);
  const [parallelWorkers, setParallelWorkers] = useState(1);
  const [startDelayMs, setStartDelayMs] = useState(200);

  const [annotationGuidelineVersion, setAnnotationGuidelineVersion] = useState("");
  const [annotationMinVersion, setAnnotationMinVersion] = useState("");
  const [annotationTopN, setAnnotationTopN] = useState(5);
  const [annotationExampleLimit, setAnnotationExampleLimit] = useState(10);

  const [ontologyRecordVersion, setOntologyRecordVersion] = useState("");
  const [ontologyContextVersion, setOntologyContextVersion] = useState("");
  const [ontologyMinExampleVersion, setOntologyMinExampleVersion] = useState("");
  const [ontologyContextMode, setOntologyContextMode] = useState<ContextMode>("full_ontology");
  const [ontologyUserInput, setOntologyUserInput] = useState(defaultPrompt);

  const [isRunning, setIsRunning] = useState(false);
  const [plannedIdsCount, setPlannedIdsCount] = useState(0);
  const [activeRegestIds, setActiveRegestIds] = useState<string[]>([]);
  const [runResults, setRunResults] = useState<RunResultItem[]>([]);
  const [runError, setRunError] = useState<string | null>(null);

  const [batchWarningRegestThreshold, setBatchWarningRegestThreshold] = useState(
    fallbackWarningThreshold
  );
  const [estimatedMinutesPerRegest, setEstimatedMinutesPerRegest] = useState(
    fallbackEstimatedMinutesPerRegest
  );

  const resetRunState = useCallback(() => {
    setIsRunning(false);
    setPlannedIdsCount(0);
    setActiveRegestIds([]);
    setRunResults([]);
    setRunError(null);
  }, []);

  return {
    idsInput,
    setIdsInput,
    includeAnnotations,
    setIncludeAnnotations,
    useOnlyExistingTerms,
    setUseOnlyExistingTerms,
    allowTextInterpretation,
    setAllowTextInterpretation,
    persistDebugOutput,
    setPersistDebugOutput,
    recreateExistingData,
    setRecreateExistingData,
    parallelWorkers,
    setParallelWorkers,
    startDelayMs,
    setStartDelayMs,
    annotationGuidelineVersion,
    setAnnotationGuidelineVersion,
    annotationMinVersion,
    setAnnotationMinVersion,
    annotationTopN,
    setAnnotationTopN,
    annotationExampleLimit,
    setAnnotationExampleLimit,
    ontologyRecordVersion,
    setOntologyRecordVersion,
    ontologyContextVersion,
    setOntologyContextVersion,
    ontologyMinExampleVersion,
    setOntologyMinExampleVersion,
    ontologyContextMode,
    setOntologyContextMode,
    ontologyUserInput,
    setOntologyUserInput,
    isRunning,
    setIsRunning,
    plannedIdsCount,
    setPlannedIdsCount,
    activeRegestIds,
    setActiveRegestIds,
    runResults,
    setRunResults,
    runError,
    setRunError,
    batchWarningRegestThreshold,
    setBatchWarningRegestThreshold,
    estimatedMinutesPerRegest,
    setEstimatedMinutesPerRegest,
    resetRunState,
  };
}
