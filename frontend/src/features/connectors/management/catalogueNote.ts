import type { TFunction } from "i18next";

import type { ReportedCatalogue, ReportedProgram } from "../../../api/connectorStatus";

/** What of the agent's model catalogue did not reach the report, in counts (R2-4, R2-5); `null` when all did. */
export function catalogueNote(t: TFunction, catalogue: ReportedCatalogue | null): string | null {
  if (catalogue === null) return null;
  if (catalogue.state === "failed")
    return t(
      catalogue.cause === null
        ? "connectors.routes.catalogueFailed"
        : `connectors.routes.catalogueFailedBecause.${catalogue.cause}`,
    );
  if (catalogue.invalid === 0 && catalogue.overBudget === 0) return null;
  return t("connectors.routes.catalogueLeftOut", {
    reported: t("connectors.routes.factCount", { count: catalogue.reported }),
    invalid: catalogue.invalid,
    overBudget: catalogue.overBudget,
  });
}

/** Optional facts the report's shared limit left out (R4-2): said, never a block; `null` when none. */
export function omittedNote(t: TFunction, omitted: number): string | null {
  return omitted === 0 ? null : t("connectors.routes.factsOmitted", { count: omitted });
}

/** Which program the agent runs, in the words of the connector's own page (ADR-0046 D-5); `null` without a known program. */
export function programNote(t: TFunction, program: ReportedProgram | null): string | null {
  if (program === null) return null;
  if (program.choice === "own") return t("connectors.providers.program.own", { version: program.version ?? "" });
  if (!program.testedPresent && program.testedVersion !== null)
    return t("connectors.providers.program.bundledMissing", { version: program.testedVersion });
  return t("connectors.providers.program.bundled", { version: program.version ?? program.testedVersion ?? "" });
}

/**
 * The tested version the PC's owner can switch to: where their own install runs, or where the
 * tested program was chosen but isn't on the PC; `null` where there is nothing to offer.
 */
export function testedVersionOffered(program: ReportedProgram | null): string | null {
  if (program?.testedVersion == null) return null;
  return program.choice === "own" || !program.testedPresent ? program.testedVersion : null;
}

export function joinedNotes(...notes: (string | null)[]): string | null {
  const shown = notes.filter((note): note is string => note !== null);
  return shown.length === 0 ? null : shown.join(" ");
}
