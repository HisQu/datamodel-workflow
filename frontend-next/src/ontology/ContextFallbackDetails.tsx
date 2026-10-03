import type { ContextFallbackReport } from "./contextFallback";


type Translate = (key: string, options?: Record<string, unknown>) => string;

interface ContextFallbackDetailsProps {
  t: Translate;
  report: ContextFallbackReport;
  translationPrefix: string;
  className?: string;
  detailsClassName?: string;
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
