import type { TFunction } from "i18next";

import type { ReportedCatalogue } from "../../../api/connectorStatus";

/** What of the agent's model catalogue did not reach the report, in counts (R2-4, R2-5); `null` when all did. */
export function catalogueNote(t: TFunction, catalogue: ReportedCatalogue | null): string | null {
  if (catalogue === null) return null;
  if (catalogue.state === "failed") return t("connectors.routes.catalogueFailed");
  if (catalogue.invalid === 0 && catalogue.overBudget === 0) return null;
  return t("connectors.routes.catalogueLeftOut", { reported: catalogue.reported, invalid: catalogue.invalid, overBudget: catalogue.overBudget });
}
