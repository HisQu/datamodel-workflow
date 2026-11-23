/**
 * A project's own page for a document version (IM-DOCUMENTS "Use Daniel's viewer itself"): the
 * page its `present_documents` Workflow rendered, framed sandboxed, with DMW's own view one
 * click away, and Render. One part for every place that shows a document's statements; it
 * takes the project, the document version, its page and what the place shows otherwise, and
 * knows nothing of the place. Documents places it today.
 */
export { default as DocumentPresentation } from "./DocumentPresentation";
export { useRenderAttempts } from "./renderAttempts";
export { loadPresentation, type Presentation } from "./presentationWorkflow";
