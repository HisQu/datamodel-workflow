import { MagnifyingGlassIcon } from "@heroicons/react/20/solid";
import { useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { appPaths } from "../../../shared/routing/appPaths";
import { parseContentAddress } from "../../../shared/references/contentReferences";
import { FORM_CONTROL_CLASS, FORM_ERROR_TEXT_CLASS } from "../../../ui/styles/formStyles";
import Field from "../../../ui/forms/Field";

/**
 * Open a document by its reference, `ID` or `ID@version`, or a segment by its reference
 * `ID@version#segment path`. Full-text search across
 * documents, terms and Threads comes later (UX-4, milestone M4).
 */
export default function OpenDocumentForm() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [reference, setReference] = useState("");
  const [invalid, setInvalid] = useState(false);

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    const address = parseContentAddress(reference);
    if (address === null) {
      setInvalid(true);
      return;
    }
    setInvalid(false);
    setReference("");
    void navigate(appPaths.sourceDocument(address.document, address.segmentPath));
  };

  return (
    <form onSubmit={handleSubmit} role="search">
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
    </form>
  );
}
