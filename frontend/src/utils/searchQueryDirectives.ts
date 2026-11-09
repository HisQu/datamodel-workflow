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
  specificHeaderAnnotationLabels?: string[];
  specificHeaderAnnotationValues?: string[];
  specificSubentryAnnotationLabels?: string[];
  specificSubentryAnnotationValues?: string[];
}

const DIRECTIVE_PATTERN =
  /\/([A-Za-z_][A-Za-z0-9_]*)(?::(\[[^/\]]*\]|[^\s/]*))?/g;

function getDirectiveValue(value: string | undefined): string {
  const trimmed = value?.trim() ?? "";
  return trimmed.startsWith("[") && trimmed.endsWith("]")
    ? trimmed.slice(1, -1).trim()
    : trimmed;
}

function parseAnnotationFilters(
  value: string | undefined
): { labels: string[]; specificLabels: string[]; specificValues: string[] } {
  const entries = getDirectiveValue(value)
    .split(",")
    .map((entry) => entry.trim())
    .filter(Boolean);
  const result = {
    labels: [] as string[],
    specificLabels: [] as string[],
    specificValues: [] as string[],
  };

  entries.forEach((entry) => {
    const equalsIndex = entry.indexOf("=");
    if (equalsIndex < 0) {
      result.labels.push(entry);
      return;
    }

    const label = entry.slice(0, equalsIndex).trim();
    const annotationValue = entry.slice(equalsIndex + 1).trim();
    if (!label || !annotationValue) {
      result.labels.push(label || entry);
      return;
    }
    result.specificLabels.push(label);
    result.specificValues.push(annotationValue);
  });

  return result;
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
          case "header_label": {
            const filters = parseAnnotationFilters(value);
            parsed.headerAnnotationLabels = filters.labels;
            if (filters.specificLabels.length > 0) {
              parsed.specificHeaderAnnotationLabels = filters.specificLabels;
              parsed.specificHeaderAnnotationValues = filters.specificValues;
            }
            break;
          }
          case "subentry_label": {
            const filters = parseAnnotationFilters(value);
            parsed.subentryAnnotationLabels = filters.labels;
            if (filters.specificLabels.length > 0) {
              parsed.specificSubentryAnnotationLabels = filters.specificLabels;
              parsed.specificSubentryAnnotationValues = filters.specificValues;
            }
            break;
          }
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
