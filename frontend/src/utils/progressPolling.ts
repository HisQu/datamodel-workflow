import { ApiError } from "./apiError";

export interface ProgressResponse<T = any> {
  success: boolean;
  step?: string;
  percent?: number;
  result?: T;
  message?: string;
}

interface PollProgressOptions<T = any> {
  fetchProgress: () => Promise<ProgressResponse<T>>;
  onProgress?: (step: string, percent: number) => void;
  inProgressDelayMs?: number;
  finalizingDelayMs?: number;
  sessionMissingDelayMs?: number;
  transientErrorDelayMs?: number;
  maxCompletionWithoutResultRetries?: number;
  maxSessionMissingRetries?: number;
  maxTransientErrorRetries?: number;
  maxUnchangedRetries?: number;
}

const TRANSIENT_HTTP_STATUSES = new Set([408, 425, 429, 500, 502, 503, 504]);

const DEFAULT_OPTIONS: Required<
  Omit<PollProgressOptions<any>, "fetchProgress" | "onProgress">
> = {
  inProgressDelayMs: 1000,
  finalizingDelayMs: 400,
  sessionMissingDelayMs: 700,
  transientErrorDelayMs: 900,
  maxCompletionWithoutResultRetries: 25,
  maxSessionMissingRetries: 12,
  maxTransientErrorRetries: 15,
  maxUnchangedRetries: 600,
};

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function normalizePercent(percent: number): number {
  if (!Number.isFinite(percent)) {
    return 0;
  }
  // Be tolerant to backends that occasionally return 0..100 instead of 0..1.
  const scaled = percent > 1 ? percent / 100 : percent;
  if (scaled < 0) {
    return 0;
  }
  if (scaled > 1) {
    return 1;
  }
  return scaled;
}

function isTransientError(error: unknown): boolean {
  if (error instanceof ApiError) {
    return TRANSIENT_HTTP_STATUSES.has(error.status);
  }

  if (error instanceof Error) {
    const lowerMessage = error.message.toLowerCase();
    return lowerMessage.includes("network") || lowerMessage.includes("failed to fetch");
  }

  return false;
}

export async function pollProgressUntilComplete<T = any>(
  options: PollProgressOptions<T>
): Promise<T> {
  const merged = { ...DEFAULT_OPTIONS, ...options };
  const { fetchProgress, onProgress } = merged;
  let completionWithoutResultRetries = 0;
  let sessionMissingRetries = 0;
  let transientErrorRetries = 0;
  let unchangedRetries = 0;
  let previousStep: string | null = null;
  let previousPercent: number | null = null;
  let previousHasResult = false;

  while (true) {
    try {
      const progressResponse = await fetchProgress();
      if (progressResponse.success) {
        sessionMissingRetries = 0;
        transientErrorRetries = 0;

        const step = progressResponse.step || "Processing...";
        const rawPercent =
          typeof progressResponse.percent === "number" ? progressResponse.percent : 0;
        const percent = normalizePercent(rawPercent);
        const hasResult = progressResponse.result !== undefined;
        const isStepComplete = step.trim().toLowerCase() === "complete";

        if (
          percent < 1.0 &&
          previousStep === step &&
          previousPercent === percent &&
          previousHasResult === hasResult
        ) {
          unchangedRetries += 1;
          if (unchangedRetries >= merged.maxUnchangedRetries) {
            throw new Error("Progress appears stalled without updates.");
          }
        } else {
          unchangedRetries = 0;
        }
        previousStep = step;
        previousPercent = percent;
        previousHasResult = hasResult;

        onProgress?.(step, percent);

        if (percent >= 1.0 || (isStepComplete && percent >= 0.9)) {
          if (progressResponse.result !== undefined) {
            return progressResponse.result;
          }

          if (
            completionWithoutResultRetries >= merged.maxCompletionWithoutResultRetries
          ) {
            throw new Error(
              "Generation completed but no result payload was returned."
            );
          }

          completionWithoutResultRetries += 1;
          onProgress?.("Finalisiere Ergebnis...", percent);
          await sleep(merged.finalizingDelayMs);
          continue;
        }

        completionWithoutResultRetries = 0;
        await sleep(merged.inProgressDelayMs);
        continue;
      }

      if (sessionMissingRetries >= merged.maxSessionMissingRetries) {
        throw new Error(progressResponse.message || "Session lost or expired");
      }

      sessionMissingRetries += 1;
      await sleep(merged.sessionMissingDelayMs);
    } catch (error) {
      if (
        isTransientError(error) &&
        transientErrorRetries < merged.maxTransientErrorRetries
      ) {
        transientErrorRetries += 1;
        await sleep(merged.transientErrorDelayMs);
        continue;
      }
      throw error;
    }
  }
}
