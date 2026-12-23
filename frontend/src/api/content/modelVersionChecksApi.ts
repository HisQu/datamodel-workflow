import { requestJson, withQuery } from "../http/httpClient";
import {
  readArray,
  readBoolean,
  readInteger,
  readNullableString,
  readObject,
  readOneOf,
  readString,
} from "../http/jsonDecoding";
import { readStringList } from "./contentDecoders";
import { ontologyPath } from "./ontologyApi";
import { CHECK_STATUSES, readCheckResults, type CheckResult, type CheckStatus } from "./reviewDecoders";

/** The checks of one model version (FR-MODEL-4): the model's shapes, competency questions and
 * consistency, as a change set's base is checked, and its process graph's beside them. */
export interface ModelVersionChecks {
  /** `<collection id>@<commit>`. */
  readonly version: string;
  /** Of the model's checks. */
  readonly status: CheckStatus;
  readonly engine: string;
  readonly results: readonly CheckResult[];
  readonly processStatus: CheckStatus;
  readonly processResults: readonly CheckResult[];
  /** The IRIs failing findings of both name as their focus, such as a term a shape rejects. */
  readonly failingFocuses: ReadonlySet<string>;
  /** Whether the version is ready for the task its reviewed examples state (ADR-0045): no merge rule, so the chip leaves it out. */
  readonly readiness: DataModelReadiness;
  /** Whether the engine stopped a check, so running them again (`again`) may get further: the server's to say (checks.md, reuse of a report). */
  readonly mayRunAgain: boolean;
}

export interface DataModelReadiness {
  readonly status: CheckStatus;
  readonly summary: string;
  /** Each example, its evidence, its questions and the shapes' terms, read as the checks list reads a check. */
  readonly cases: readonly CheckResult[];
}

/** The checks of the model version; `commit` `null` checks the latest. The server keeps the
 * report of the few most recent versions, so a second look does not run them again; a report
 * whose checks did not finish in time is kept for looks only, and `again` runs them again
 * (checks.md, reuse of a report). */
export function readModelVersionChecks(
  projectId: string,
  commit: string | null,
  signal?: AbortSignal,
  again = false,
): Promise<ModelVersionChecks> {
  return requestJson({
    method: "GET",
    path: withQuery(ontologyPath(projectId, "checks"), { version: commit, again: again ? "true" : null }),
    signal,
    decodeResponse: readModelVersionChecksBody,
  });
}

export function readModelVersionChecksBody(body: unknown): ModelVersionChecks {
  const report = readObject(body, "model version checks");
  const process = readObject(report["process"], "process checks");
  const readiness = readObject(report["readiness"], "readiness");
  return {
    version: readString(report, "version"),
    status: readOneOf(report, "status", CHECK_STATUSES),
    engine: readString(report, "engine"),
    results: readCheckResults(report["results"]),
    processStatus: readOneOf(process, "status", CHECK_STATUSES),
    processResults: readCheckResults(process["results"]),
    failingFocuses: new Set([...failingFocuses(report["results"]), ...failingFocuses(process["results"])]),
    readiness: {
      status: readOneOf(readiness, "status", CHECK_STATUSES),
      summary: readString(readiness, "summary"),
      cases: readArray(readiness["cases"], "readiness cases", (item) => {
        const readinessCase = readObject(item, "readiness case");
        return {
          checkId: readString(readinessCase, "check_id"),
          kind: readString(readinessCase, "kind"),
          status: readOneOf(readinessCase, "status", CHECK_STATUSES),
          title: readNullableString(readinessCase, "title"),
          summary: readString(readinessCase, "summary"),
          // A readiness case lists its problems as text, without a severity.
          findings: readStringList(readinessCase, "findings").map((message) => ({ message, severity: null })),
          findingCount: readInteger(readinessCase, "finding_count"),
          ruleSet: null,
          consolidation: null,
          answer: null,
          cannotRunReason: null,
          solutionCount: null,
        };
      }),
    },
    mayRunAgain: readBoolean(report, "may_run_again"),
  };
}

/** The IRIs failing results' findings focus on; `<iri>` as the engine writes them. */
function failingFocuses(value: unknown): string[] {
  return readArray(value, "check results", (item) => {
    const result = readObject(item, "check result");
    if (readString(result, "status") !== "fail") return [];
    return readArray(result["findings"], "findings", (finding) =>
      readNullableString(readObject(finding, "finding"), "focus"),
    );
  })
    .flat()
    .flatMap((focus) => (focus !== null && focus.startsWith("<") && focus.endsWith(">") ? [focus.slice(1, -1)] : []));
}
