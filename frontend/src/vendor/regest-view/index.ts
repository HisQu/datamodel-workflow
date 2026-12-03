/**
 * The regest view (HisQu/fco-viewer `dmw-view`): a source text part by part with its statements' marks, each
 * statement's card beside its part, the conclusions and the entity cards, laid out by a view profile. An app hosts it:
 * it provides its parts once (`provideRegestHost`), reads what the view shows (`cards`, `views`) and draws the marked
 * text (`text`); the view raises what a reader does (`actions`). DMW pins this folder (`just regest-view pin`).
 */
export { RegestActionsContext, type AskSubject, type RegestActions, type TermLinkProps } from "./actions";
export { provideRegestHost, type AboxViews, type MarkedTextProps, type RegestHost, type TermCards, type ViewDocument, type ViewRead } from "./host";
export { servedResults, type ServedRegestView } from "./servedView";
export { viewProfileOf, NO_VIEW_PROFILE, type AboxViewProfile } from "./statements/statementModel";
export { isLaidOut, modelCommits, type PlacedStatement, type RegestResult } from "./view/regestParts";
export { regestDocument } from "./view/regestProjection";
export { default as TextWithStatements } from "./view/TextWithStatements";
