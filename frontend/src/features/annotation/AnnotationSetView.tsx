import { useCallback, useMemo } from "react";
import { Trans, useTranslation } from "react-i18next";
import { Link } from "react-router";
import { readAuthoredItem } from "../../api/content/authoring/processAuthoringApi";
import { readSourceDocument, type SourceDocument } from "../../api/content/sourcesApi";
import { isAbortError } from "../../api/http/httpClient";
import type { AnnotationSet } from "../../api/threads/liveMessages";
import ErrorNotice from "../../errors/ErrorNotice";
import { reportUiError, toUiError, type UiError } from "../../errors/uiError";
import { useLoad } from "../../shared/loading/useLoad";
import { parseContentAddress, parseDocumentVersionRef } from "../../shared/references/contentReferences";
import { appPaths } from "../../shared/routing/appPaths";
import CopyReference from "../../ui/content/CopyReference";
import LoadingIndicator from "../../ui/feedback/LoadingIndicator";
import ItemReferenceName from "../items/ItemReferenceName";
import DocumentVersionName from "../sources/document/DocumentVersionName";
import { documentDisplayName, segmentDisplayName } from "../sources/document/documentNames";
import AnnotationTextEditor from "./AnnotationTextEditor";
import { groupByDocument, placeAnnotations, type IndexedAnnotation } from "./annotationPlacement";

/** One document version the annotations lie in, as read. Each is read on its own. */
type DocumentText =
  | { readonly status: "loaded"; readonly document: SourceDocument }
  | { readonly status: "failed"; readonly error: UiError }
  /** The annotations name the document without an exact version. */
  | { readonly status: "notExact" };

interface AnnotatedTexts {
  readonly documents: ReadonlyMap<string, DocumentText>;
  /** The label list version's name and the readable name of each of its label keys; without them, labels show by key. */
  readonly labelListName: string | null;
  readonly labelNames: ReadonlyMap<string, string>;
}

const NO_LABEL_NAMES: ReadonlyMap<string, string> = new Map();

/**
 * An annotation set (W-6) on the text it annotates: each segment of the exact document
 * version, its spans in label colours with the label names, as v1's span view showed them.
 *
 * Read-only for now. Editing in a review (it needs the edited answer to update the merged
 * proposal) turns on the editor's `editable` in `AnnotatedDocument`: each span's `id` is
 * its index in the set, and `documentOffsetsOf` turns a selected span back into the
 * server's offsets.
 */
export default function AnnotationSetView({ output }: { output: AnnotationSet }) {
  const { t } = useTranslation();
  const groups = useMemo(() => groupByDocument(output), [output]);
  // Load by the references' text, so a new object holding the same set doesn't load again.
  const documentReferences = [...groups.keys()].join(" ");
  const labelList = output.label_list;
  const load = useCallback(async (signal: AbortSignal): Promise<AnnotatedTexts> => {
    const [documents, labels] = await Promise.all([
      Promise.all(documentReferences.split(" ").map(async (reference) => [reference, await readDocumentText(reference, signal)] as const)),
      readAuthoredItem(labelList, signal).catch(() => null),
    ]);
    const definition = labels?.content?.kind === "label_list" ? labels.content.definition : null;
    return {
      documents: new Map(documents),
      labelListName: labels?.name ?? null,
      labelNames: new Map(definition?.labels.map((label) => [label.key, label.name]) ?? []),
    };
  }, [documentReferences, labelList]);
  const { state, reload } = useLoad(load);
  const texts = state.status === "loaded" ? state.value : null;
  const main = texts?.documents.get(output.document);

  return (
    <section className="space-y-2 text-sm">
      <p>
        <Trans
          i18nKey="threads.output.annotations"
          count={output.annotations.length}
          components={{
            document: <DocumentVersionName reference={output.document} knownName={main?.status === "loaded" ? documentDisplayName(main.document) : null} />,
            labels: <ItemReferenceName reference={output.label_list} knownName={texts?.labelListName ?? null} />,
          }}
        />
      </p>
      <details className="text-xs">
        <summary className="app-text-muted cursor-pointer">{t("threads.output.annotationDetails")}</summary>
        <dl className="mt-1 space-y-1">
          {[...groups.keys()].map((reference) => <ReferenceRow key={reference} term={t("threads.output.annotationDocument")} reference={reference} />)}
          <ReferenceRow term={t("threads.output.annotationLabelList")} reference={output.label_list} />
        </dl>
      </details>
      {state.status === "loading" ? <LoadingIndicator label={t("threads.output.annotationsLoading")} className="justify-start" /> : null}
      {state.status === "failed" ? (
        <>
          <ErrorNotice error={state.error} onRetry={reload} compact />
          <UnplacedAnnotations annotations={output.annotations.map((annotation, index) => ({ index, annotation }))} labelNames={NO_LABEL_NAMES} />
        </>
      ) : null}
      {texts === null ? null : [...groups]
        // The set's document is named in the heading; its text shows only if annotations lie in it.
        .filter(([, annotations]) => annotations.length > 0 || groups.size === 1)
        .map(([reference, annotations]) => (
          <AnnotatedDocument
            key={reference}
            reference={reference}
            text={texts.documents.get(reference) ?? { status: "notExact" }}
            annotations={annotations}
            labelNames={texts.labelNames}
            named={reference !== output.document}
            onRetry={reload}
          />
        ))}
    </section>
  );
}

async function readDocumentText(reference: string, signal: AbortSignal): Promise<DocumentText> {
  const version = parseDocumentVersionRef(reference);
  if (version === null) {
    return { status: "notExact" };
  }
  try {
    return { status: "loaded", document: await readSourceDocument(version, signal) };
  } catch (caught) {
    if (isAbortError(caught)) {
      throw caught;
    }
    const error = toUiError(caught);
    reportUiError(error);
    return { status: "failed", error };
  }
}

function ReferenceRow({ term, reference }: { term: string; reference: string }) {
  return (
    <div className="flex flex-wrap items-center gap-x-2">
      <dt className="app-text-muted">{term}</dt>
      <dd className="flex min-w-0 items-center gap-1 break-all font-mono text-[11px]">
        {reference}
        <CopyReference value={reference} />
      </dd>
    </div>
  );
}

interface AnnotatedDocumentProps {
  reference: string;
  text: DocumentText;
  annotations: readonly IndexedAnnotation[];
  labelNames: ReadonlyMap<string, string>;
  /** Whether to name the document: when it is not the one the heading names (W-15). */
  named: boolean;
  onRetry: () => void;
}

function AnnotatedDocument({ reference, text, annotations, labelNames, named, onRetry }: AnnotatedDocumentProps) {
  const { t } = useTranslation();
  const document = text.status === "loaded" ? text.document : null;
  const placement = useMemo(() => (document === null ? null : placeAnnotations(document, annotations)), [document, annotations]);
  const version = parseDocumentVersionRef(reference);
  return (
    <div className="space-y-3">
      {named ? <h4 className="text-xs font-semibold"><DocumentVersionName reference={reference} knownName={document === null ? null : documentDisplayName(document)} /></h4> : null}
      {text.status === "failed" ? <ErrorNotice error={text.error} onRetry={onRetry} compact /> : null}
      {placement?.segments.map((segment) => {
        const name = segment.segmentPath === "" ? null : segmentDisplayName(segment.segmentPath);
        return (
          <div key={segment.segmentPath}>
            {name === null || version === null ? null : (
              <h4 className="mb-1 text-xs font-semibold">
                <Link to={appPaths.sourceDocument(version, segment.segmentPath)} title={`${reference}#${segment.segmentPath}`} className="app-link">{name}</Link>
              </h4>
            )}
            <AnnotationTextEditor
              text={segment.text}
              entities={segment.annotations}
              labelNames={labelNames}
              selectLabel={t("threads.output.annotationLabel")}
              addLabel={t("threads.output.annotationAdd")}
              deleteLabel={t("threads.output.annotationDelete")}
              annotationListLabel={name === null ? t("threads.output.annotationsInText") : t("threads.output.annotationsInSegment", { segment: name })}
            />
          </div>
        );
      })}
      <UnplacedAnnotations annotations={placement?.unplaced ?? annotations} labelNames={labelNames} />
    </div>
  );
}

/** Annotations the text can't show: their label, quote and segment, as v1 listed them. */
function UnplacedAnnotations({ annotations, labelNames }: { annotations: readonly IndexedAnnotation[]; labelNames: ReadonlyMap<string, string> }) {
  const { t } = useTranslation();
  if (annotations.length === 0) {
    return null;
  }
  return (
    <div className="text-xs">
      <p className="app-text-muted">{t("threads.output.annotationsUnplaced")}</p>
      <ul className="space-y-0.5">
        {annotations.map(({ index, annotation }) => {
          const segmentPath = parseContentAddress(annotation.segment)?.segmentPath ?? null;
          return (
            <li key={index}>
              {labelNames.get(annotation.label) ?? annotation.label}: <q>{annotation.quote}</q>
              {segmentPath === null ? null : <span className="app-text-muted" title={annotation.segment}> ({segmentDisplayName(segmentPath)})</span>}
              {annotation.note === "" ? null : <span className="app-text-muted"> {annotation.note}</span>}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
