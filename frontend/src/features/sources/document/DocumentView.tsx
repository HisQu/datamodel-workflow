import type { SourceDocument } from "../../../api/sourcesApi";
import DocumentSegments from "./DocumentSegments";
import DocumentText from "./DocumentText";

/** One document version: its text by segment with annotations (UX-27). */
export default function DocumentView({ document }: { document: SourceDocument }) {
  return (
    <article className="flex-1 space-y-8 p-4">
      <DocumentText text={document.fullText} />
      <DocumentSegments document={document.ref} segments={document.segments} />
    </article>
  );
}
