import type { SourceDocument } from "../../../api/content/sourcesApi";
import DocumentMetadata from "./DocumentMetadata";
import DocumentSegments from "./DocumentSegments";
import DocumentText from "./DocumentText";

interface DocumentViewProps {
  document: SourceDocument;
  focusedSegmentPath: string | null;
}

/** One document version: its metadata, its text, and its text by segment with annotations (UX-27). */
export default function DocumentView({ document, focusedSegmentPath }: DocumentViewProps) {
  return (
    <article className="flex-1 space-y-8 p-4">
      <DocumentMetadata metadata={document.metadata} />
      <DocumentText text={document.fullText} />
      <DocumentSegments document={document.ref} segments={document.segments} focusedSegmentPath={focusedSegmentPath} metadata={document.metadata} />
    </article>
  );
}
