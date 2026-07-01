import React from "react";

type Translate = (key: string, options?: Record<string, unknown>) => string;

export interface PromptTokenReportContainer {
  prompt_token_report?: Record<string, unknown>;
  promptTokenReport?: Record<string, unknown>;
}

interface ContextFallbackReport {
  did_fallback?: unknown;
  applied?: unknown;
  dropped?: unknown;
  reference_original_tokens?: unknown;
  reference_final_tokens?: unknown;
  examples_original_tokens?: unknown;
  examples_final_tokens?: unknown;
  final_context_tokens?: unknown;
  limit_tokens?: unknown;
}

interface ContextFallbackDetailsProps {
  t: Translate;
  report: ContextFallbackReport;
  translationPrefix: string;
  className?: string;
  detailsClassName?: string;
}

export function getContextFallbackReport(source: PromptTokenReportContainer | null) {
  const report = source?.prompt_token_report ?? source?.promptTokenReport;
  if (!report || typeof report !== "object") {
    return null;
  }
  const stage1 = (report as { stage1?: unknown }).stage1;
  if (!stage1 || typeof stage1 !== "object") {
    return null;
  }
  const fallback = (stage1 as { contextFallback?: unknown }).contextFallback;
  if (!fallback || typeof fallback !== "object") {
    return null;
  }
  const typed = fallback as ContextFallbackReport;
  return typed.did_fallback ? typed : null;
}

const formatFallbackList = (value: unknown) =>
  Array.isArray(value) ? value.map((item) => String(item)).join(", ") : "";

const formatFallbackNumber = (value: unknown) =>
  typeof value === "number" && Number.isFinite(value) ? value.toLocaleString() : "n/a";

export default function ContextFallbackDetails({
  t,
  report,
  translationPrefix,
  className,
  detailsClassName = "mt-2 space-y-1",
}: ContextFallbackDetailsProps) {
  const applied = formatFallbackList(report.applied);
  const dropped = formatFallbackList(report.dropped);

  return (
    <details className={className}>
      <summary className="cursor-pointer select-none font-medium">
        {t(`${translationPrefix}.detailsSummary`)}
      </summary>
      <div className={detailsClassName}>
        <p>{t(`${translationPrefix}.message`)}</p>
        {applied ? (
          <p>
            {t(`${translationPrefix}.applied`, {
              actions: applied,
            })}
          </p>
        ) : null}
        {dropped ? (
          <p>
            {t(`${translationPrefix}.dropped`, {
              items: dropped,
            })}
          </p>
        ) : null}
        <p>
          {t(`${translationPrefix}.tokens`, {
            refBefore: formatFallbackNumber(report.reference_original_tokens),
            refAfter: formatFallbackNumber(report.reference_final_tokens),
            examplesBefore: formatFallbackNumber(report.examples_original_tokens),
            examplesAfter: formatFallbackNumber(report.examples_final_tokens),
            contextAfter: formatFallbackNumber(report.final_context_tokens),
            limit: formatFallbackNumber(report.limit_tokens),
          })}
        </p>
      </div>
    </details>
  );
}
