import type { TFunction } from "i18next";
import type { ResourceAccess, ResourceSize } from "./resourceAccess";
import type { StepContext } from "./stepContext";

/**
 * The words of the context map, shared by the panel and the step cards, so both say the
 * same. Numbers are formatted for the interface language.
 */

/** An agent step's limits, each count in its number: "At most 1 tool round and 20 tool runs, 60 s." */
export function agentLimitsText(
  limits: {
    readonly maximum_tool_rounds: number;
    readonly maximum_tool_runs: number;
    readonly timeout_seconds: number;
  },
  t: TFunction,
): string {
  return t("workflows.context.agentLimits", {
    rounds: t("workflows.context.toolRounds", { count: limits.maximum_tool_rounds }),
    runs: t("workflows.context.toolRuns", { count: limits.maximum_tool_runs }),
    seconds: limits.timeout_seconds,
  });
}

export function sizeText(size: ResourceSize | null, t: TFunction, language: string | undefined): string {
  if (size === null) {
    return t("workflows.context.size.unknown");
  }
  const parts = [
    size.items === null ? null : t("workflows.context.size.items", { count: size.items }),
    size.terms === null ? null : t("workflows.context.size.terms", { count: size.terms }),
    size.bytes === null ? null : bytesText(size.bytes, language),
  ].filter((part) => part !== null);
  return parts.length === 0 ? t("workflows.context.size.unknown") : parts.join(" · ");
}

export function bytesText(bytes: number, language: string | undefined): string {
  const [value, unit] =
    bytes >= 1_000_000 ? [bytes / 1_000_000, "megabyte"] : bytes >= 1000 ? [bytes / 1000, "kilobyte"] : [bytes, "byte"];
  return new Intl.NumberFormat(language, {
    style: "unit",
    unit,
    unitDisplay: "narrow",
    maximumFractionDigits: 1,
  }).format(value);
}

/** What a read is, by its name: a selector's subject has a text of its own. */
export function readName(read: ResourceAccess, t: TFunction): string {
  return t(`workflows.context.names.${read.name}`, { defaultValue: read.name });
}

export function limitsText(read: ResourceAccess, t: TFunction): string {
  return read.limits.map((limit) => t(`workflows.context.limits.${limit.key}`, { value: limit.value })).join(" · ");
}

/** The one line a step card shows in the context view; `null` for a step without one. */
export function cardLine(context: StepContext, t: TFunction, language: string | undefined): string | null {
  const numbers = new Intl.NumberFormat(language);
  if (context.agent !== null) {
    return t("workflows.context.card.agent", {
      tokens: numbers.format(context.agent.knownTokens),
      tools: t("workflows.context.card.toolCount", { count: context.agent.tools.length }),
    });
  }
  if (context.tool !== null) {
    // Its time limit only: how a tool runs is no card's word (Johannes, 4 Nov: "llm slop ... like kein embedding modell").
    const seconds = context.tool.limits.timeoutSeconds;
    return seconds === null ? null : t("workflows.context.card.tool", { seconds });
  }
  return null;
}
