import type { components } from "../api/schema.generated";

export type ContextFallbackReport = components["schemas"]["ContextFallbackReport"];

type PromptTokenReport = components["schemas"]["OntologyPromptTokenReport"];

export function getContextFallbackReport(source: {
  prompt_token_report?: PromptTokenReport;
  promptTokenReport?: PromptTokenReport;
} | null): ContextFallbackReport | null {
  const report = (source?.prompt_token_report ?? source?.promptTokenReport)?.stage1?.contextFallback;
  return report?.did_fallback ? report : null;
}
