import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { readSourceDocument } from "../../../api/content/sourcesApi";
import type { AnnotationSet } from "../../../api/threads/liveMessages";
import { appPaths } from "../../../shared/routing/appPaths";
import { useLoad } from "../../../shared/loading/useLoad";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";

/** Resolve the pinned document, so old entries keep their original document name. */
export default function AnnotationOutput({ output }: { output: AnnotationSet }) {
  const { t } = useTranslation();
  const reference = output.document;
  const load = useCallback(async (signal: AbortSignal) => {
    const version = parseDocumentVersionRef(reference);
    if (version === null) return null;
    const document = await readSourceDocument(version, signal);
    return document.metadata["title"]?.trim() || document.key;
  }, [reference]);
  const { state } = useLoad(load);
  const version = parseDocumentVersionRef(reference);
  const name = state.status === "loaded" ? state.value ?? reference : reference;
  const heading = t("threads.output.annotations", { count: output.annotations.length, document: name, labels: output.label_list });
  return (
    <div className="space-y-1 text-sm">
      <p>{version === null ? heading : <Link to={appPaths.sourceDocument(version)} title={reference} className="app-link underline">{heading}</Link>}</p>
      <ul className="space-y-0.5 text-xs">
        {output.annotations.map((annotation) => (
          <li key={`${annotation.segment}:${String(annotation.start)}:${String(annotation.end)}:${annotation.label}`}>
            <span className="app-chip mr-1 px-1.5 py-0 text-[10px]">{annotation.label}</span>
            <q>{annotation.quote}</q>
            <span className="app-text-muted ml-1 font-mono text-[10px]">{annotation.segment}</span>
            {annotation.note === "" ? null : <span className="app-text-muted"> — {annotation.note}</span>}
          </li>
        ))}
      </ul>
    </div>
  );
}
