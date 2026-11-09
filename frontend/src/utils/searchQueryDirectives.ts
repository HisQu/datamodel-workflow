import {
  FulltextScoringOption,
  RegestTypeFilter,
} from "../types/regestTypes";

export interface ParsedSearchQuery {
  query: string;
  clear?: boolean;
  regestType?: RegestTypeFilter;
  scoringOption?: FulltextScoringOption;
  searchOntologyBoxes?: boolean;
  headerAnnotationLabels?: string[];
  subentryAnnotationLabels?: string[];
}

const DIRECTIVE_PATTERN =
  /\/([A-Za-z_][A-Za-z0-9_]*)(?::(\[[^/\]]*\]|[^\s/]*))?/g;

function getDirectiveValue(value: string | undefined): string {
  const trimmed = value?.trim() ?? "";
  return trimmed.startsWith("[") && trimmed.endsWith("]")
    ? trimmed.slice(1, -1).trim()
    : trimmed;
}

function parseLabels(value: string | undefined): string[] {
  const labelValue = getDirectiveValue(value);
  if (!labelValue) {
    return [];
  }
  return Array.from(
    new Set(
      labelValue
        .split(",")
        .map((label) => label.trim())
        .filter(Boolean)
    )
  );
}

export function parseSearchQueryDirectives(rawQuery: string): ParsedSearchQuery {
  if (/\/[A-Za-z_][A-Za-z0-9_]*=/.test(rawQuery)) {
    throw new Error("Use ':' instead of '=' to assign search directive values.");
  }

  const parsed: ParsedSearchQuery = { query: rawQuery };

  parsed.query = rawQuery
    .replace(
      DIRECTIVE_PATTERN,
      (_match, name: string, value?: string) => {
        switch (name) {
          case "clear":
            if (value !== undefined) {
              throw new Error("The /clear directive does not accept a value.");
            }
            parsed.clear = true;
            break;
          case "type": {
            const type = getDirectiveValue(value);
            parsed.regestType =
              type === "all" ||
              type === "raw" ||
              type === "annotated" ||
              type === "ontology"
                ? type
                : "all";
            break;
          }
          case "scoring": {
            const scoring = getDirectiveValue(value);
            parsed.scoringOption =
              scoring === "constant" || scoring === "Bm_25"
                ? scoring
                : "constant";
            break;
          }
          case "search_ontology":
            if (value !== undefined) {
              throw new Error(
                "The /search_ontology directive does not accept a value."
              );
            }
            parsed.searchOntologyBoxes = true;
            break;
          case "header_label":
            parsed.headerAnnotationLabels = parseLabels(value);
            break;
          case "subentry_label":
            parsed.subentryAnnotationLabels = parseLabels(value);
            break;
          default:
            throw new Error(`Unknown search directive: /${name}`);
        }
        return " ";
      }
    )
    .replace(/\s+/g, " ")
    .trim();

  return parsed;
}

export function resolveAnnotationLabels(
  requestedLabels: string[],
  availableLabels: string[]
): string[] {
  const available = new Set(availableLabels);
  return requestedLabels.every((label) => available.has(label))
    ? requestedLabels
    : [];
}
