import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { findLatestDocumentVersion } from "../../../api/content/sourcesApi";
import { useLoad } from "../../../shared/loading/useLoad";
import { formatCollectionVersionRef, type CollectionVersionRef, type DocumentVersionRef } from "../../../shared/references/contentReferences";
import Chip from "../../../ui/feedback/Chip";
import { labelOf, useVersionLabels } from "../../versions/labels/useVersionLabels";

interface DocumentVersionLabelProps {
  reference: DocumentVersionRef;
  /** The latest version of the corpus that holds the document; `null` while it is unknown. */
  corpusVersion: CollectionVersionRef | null;
  projectId: string | null;
}

/**
 * Which version of its document this is, by its corpus's release, never its hash (F77; ADR-0033:
 * a corpus labels itself): "Latest version 1.1.0" when it is the version the corpus's latest
 * version holds ("Latest version" until that label is read), "Older version" otherwise, nothing
 * until the document's latest version is known. The exact reference is the copy control's.
 */
export default function DocumentVersionLabel({ reference, corpusVersion, projectId }: DocumentVersionLabelProps) {
  const { t } = useTranslation();
  const { documentId, version } = reference;
  const load = useCallback((signal: AbortSignal) => findLatestDocumentVersion(documentId, signal), [documentId]);
  const { state: latest } = useLoad(load);
  const corpusReference = corpusVersion === null ? null : formatCollectionVersionRef(corpusVersion);
  const labels = useVersionLabels(projectId ?? "", {
    itemVersions: [],
    collectionVersions: projectId === null || corpusReference === null ? [] : [corpusReference],
  });
  if (latest.status !== "loaded") return null;
  const label = labelOf(labels, corpusReference);
  let name: string;
  if (latest.value.version !== version) {
    name = t("sources.document.olderVersion");
  } else {
    name = label === null ? t("sources.corpus.latest") : t("sources.corpus.latestLabelled", { version: label.version });
  }
  return <Chip size="regular">{name}</Chip>;
}
