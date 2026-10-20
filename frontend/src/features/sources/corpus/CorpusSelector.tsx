import { useTranslation } from "react-i18next";
import { formatCollectionVersionRef } from "../../../shared/references/contentReferences";
import CopyReference from "../../../ui/content/CopyReference";
import { FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import { useCorpusSelection } from "./corpusSelectionContext";

/** Which corpus the Sources section shows, and its version. A choice only when there are several. */
export default function CorpusSelector() {
  const { t } = useTranslation();
  const { corpora, selectedCorpus, selectCorpus } = useCorpusSelection();

  if (corpora?.status !== "loaded" || selectedCorpus === null) {
    return null;
  }
  return (
    <div className="space-y-1">
      {corpora.value.length > 1 ? (
        <>
          <label htmlFor="corpus-selector" className="sr-only">{t("sources.corpus.label")}</label>
          <select
            id="corpus-selector"
            className={FORM_SELECT_CLASS}
            value={selectedCorpus.corpusId}
            onChange={(event) => {
              selectCorpus(event.target.value);
            }}
          >
            {corpora.value.map((corpus) => (
              <option key={corpus.corpusId} value={corpus.corpusId}>{corpus.name}</option>
            ))}
          </select>
        </>
      ) : (
        <p className="app-title px-1 text-sm font-semibold">{selectedCorpus.name}</p>
      )}
      <p className="app-text-muted flex items-center gap-1 px-1 text-xs">
        {t("sources.corpus.latestVersion")}
        <CopyReference value={formatCollectionVersionRef(selectedCorpus.latestVersion)} />
      </p>
    </div>
  );
}
