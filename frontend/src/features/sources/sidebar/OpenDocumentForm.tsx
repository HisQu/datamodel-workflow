import { MagnifyingGlassIcon } from "@heroicons/react/20/solid";
import { useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import ErrorNotice from "../../../errors/ErrorNotice";
import { toUiError, type UiError } from "../../../errors/uiError";
import { appPaths } from "../../../shared/routing/appPaths";
import { parseContentAddress } from "../../../shared/references/contentReferences";
import { FORM_CONTROL_CLASS, FORM_ERROR_TEXT_CLASS } from "../../../ui/styles/formStyles";
import Field from "../../../ui/forms/Field";
import { findDocumentByKey } from "../../search";

/**
 * Open a document by its key, as its corpus writes it in full or short (`10300058`, `3/58`), or
 * by its reference, `ID` or `ID@version`; either may end in `#segment path`. A key is looked up
 * first through the one search, which owns the corpora's key forms (TR-B4-03); what isn't a key
 * opens as a reference, and the server checks it. Full-text search is the sidebar's
 * `CorpusSearch` (F20).
 */
export default function OpenDocumentForm({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [reference, setReference] = useState("");
  const [invalid, setInvalid] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<UiError | null>(null);

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    const address = parseContentAddress(reference);
    if (address === null) {
      setInvalid(true);
      return;
    }
    setInvalid(false);
    setFailure(null);
    setBusy(true);
    findDocumentByKey(projectId, address.document.documentId).then(
      (hit) => {
        setBusy(false);
        setReference("");
        const document = hit === null ? address.document : { documentId: hit.document.documentId, version: address.document.version ?? hit.document.version };
        void navigate(appPaths.sourceDocument(document, address.segmentPath));
      },
      (caught: unknown) => {
        setBusy(false);
        setFailure(toUiError(caught));
      },
    );
  };

  return (
    <form onSubmit={handleSubmit} role="search" aria-busy={busy}>
      <Field
        id="open-document-reference"
        labelHidden
        label={t("sources.open.label")}
        errors={invalid ? <p className={FORM_ERROR_TEXT_CLASS}>{t("sources.open.invalid")}</p> : undefined}
      >
        {(control) => (
          <div className="relative">
            <MagnifyingGlassIcon
              className="app-text-muted pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2"
              aria-hidden="true"
            />
            <input
              {...control}
              type="text"
              value={reference}
              disabled={busy}
              onChange={(event) => {
                setReference(event.target.value);
              }}
              placeholder={t("sources.open.placeholder")}
              title={t("sources.open.syntax")}
              className={`${FORM_CONTROL_CLASS} pl-9 pr-3`}
              aria-invalid={invalid}
            />
          </div>
        )}
      </Field>
      {failure === null ? null : <ErrorNotice error={failure} compact />}
    </form>
  );
}
