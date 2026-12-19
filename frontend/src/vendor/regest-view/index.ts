/**
 * The regest view (HisQu/fco-viewer `dmw-view`): a source text part by part with its statements' marks, each
 * statement's card beside its part, the conclusions and the entity cards, laid out by a view profile. An app hosts it:
 * it provides its parts once (`provideRegestHost`), reads what the view shows (`cards`, `views`) and draws the marked
 * text (`text`); the view raises what a reader does (`actions`). DMW pins this folder (`just regest-view pin`).
 */
export { RegestActionsContext, type AskSubject, type RegestActions, type TermLinkProps } from "./actions";
export { isJsonObject, provideRegestHost, type AboxViews, type MarkedTextProps, type RegestHost, type TermCards, type ViewDocument, type ViewRead } from "./host";
export { anchorProblems, commitOf, termCardsOf, type ServedIndividual, type ServedRegestView, type ServedResult, type ServedRow, type ServedStatement, type ServedValue } from "./servedView";
// The statement cards on their own, as an app shows them beside other data (DMW's knowledge data pages).
export { DETAIL_LEVELS, DetailLevelContext, useDetailLevel, type DetailLevel } from "./statements/detailLevel";
export {
  absorbNamedIndividuals,
  classesAbove,
  describeStatement,
  isEvidenceIndividual,
  layOutStatement,
  mostSpecificClasses,
  nestSaid,
  NO_VIEW_PROFILE,
  viewProfileOf,
  type AboxViewProfile,
  type EntityGroupShape,
  type Individual,
  type NestedDescription,
  type ShownStatement,
  type StatementCardShape,
  type StatementDescription,
  type StatementLayout,
} from "./statements/statementModel";
export { default as StatementRow } from "./statements/StatementRow";
export { DescriptionRows, type StatementReferences, type ValueReadings } from "./statements/StatementSummary";
export { useCardMore } from "./statements/useCardMore";
export { readDate, type ReadDate } from "./statements/valueReadings";
export { sharedProfile } from "./statements/viewReads";
export { isLaidOut, modelCommits, wordsOf, type PlacedStatement, type RegestResult } from "./view/regestParts";
export { regestDocument } from "./view/regestProjection";
export { default as TextWithStatements } from "./view/TextWithStatements";
export type { StatementExtra } from "./view/PartStatements";
