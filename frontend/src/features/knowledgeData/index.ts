/**
 * Knowledge data: a project's accepted results and their releases. Code outside the folder
 * imports only what is exported here (DR-A-08).
 */
/** Whether the starter may answer a Workflow's release steps, asked before the Run starts (12 Nov 10:38). */
export { RELEASE_ACTION } from "./releases/releasePermission";
/** Project › General › Document view: which view the project's documents read with (document-view.md DV-2). */
export { default as DocumentViewField } from "./abox/documentView/DocumentViewField";
export { proposalPath } from "./extractions/proposalPath";
/** The one view of instance data (F154), and a set not recorded as a result as it draws it. */
export { default as ABoxView } from "./abox/ABoxView";
/** How the instance-data view lays statements out, for the regest's sections drawn from the same layout (C-B7 AB-5). */
export {
  absorbNamedIndividuals,
  classesAbove,
  describeStatement,
  isEvidenceIndividual,
  layOutStatement,
  mostSpecificClasses,
  nestSaid,
  NO_VIEW_PROFILE,
  type AboxViewProfile,
  type EntityGroupShape,
  type Individual,
  type ShownStatement,
  type StatementCardShape,
  type StatementLayout,
  viewProfileOf,
} from "../../vendor/regest-view";
/** A term a statement uses, opening on the Data model beside (F75). */
export { default as TermLink } from "./abox/TermLink";
/** Shared property/value presentation; each data adapter retains its own semantics. */
export { StatementRow } from "../../vendor/regest-view";
/** How a statement's dates and amounts read as one value, by the project's profile. */
export type { StatementReferences, ValueReadings } from "../../vendor/regest-view";
export { DescriptionRows } from "../../vendor/regest-view";
export { useCardMore } from "../../vendor/regest-view";
/** A date as one date, for each text's date in the regest's heads (Daniel's viewer). */
export { readDate, type ReadDate } from "../../vendor/regest-view";
export type { NestedDescription, StatementDescription } from "../../vendor/regest-view";
/** Daniel's three levels of detail, one choice for the whole regest. */
export { DETAIL_LEVELS, DetailLevelContext, useDetailLevel, type DetailLevel } from "../../vendor/regest-view";
/** The person's reading rounds (a validation study), listed with the documents. */
export { default as ReadingRoundsList } from "./readingRounds/ReadingRoundsList";
