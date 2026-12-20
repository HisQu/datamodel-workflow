/**
 * Select something an agent or a person made and ask the agent about it (F96): the one way a
 * selection becomes a chat reference. Views wrap what they show in `SelectionToChat` or
 * offer `AskInChatButton`; the Thread's composer shows and sends what was picked.
 */
export { messageWithReferences, type ChatReference } from "./chatReference";
export { default as ReferenceChips } from "./ReferenceChips";
export { removeFromChat, takeFromChat, useChatDestination, useChatReferences } from "./referenceTray";
export {
  AskInChatButton,
  CHAT_SELECTION_ITEM,
  CHAT_SELECTION_OFFERED,
  default as SelectionToChat,
} from "./SelectionToChat";
export { StatementCorrectionContext, useStatementCorrection, type StatementCorrection } from "./statementCorrection";
