import { useTranslation } from "react-i18next";
import Field from "../../../ui/forms/Field";
import { classNames } from "../../../ui/styles/classNames";
import { FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import SearchQueryField from "../query/SearchQueryField";
import type { ArtifactSearch } from "./useArtifactSearch";

/** The artifacts tab's query and type filter. The library search has fuzzy words in every mode. */
export default function ArtifactSearchControls({ search }: { search: ArtifactSearch }) {
  const { t } = useTranslation();
  return (
    <div className="space-y-2">
      <SearchQueryField query={search.query} onQueryChange={search.setQuery} fuzzy="available" label={t("search.artifacts.field")} />
      <Field label={t("search.artifacts.type")} layout="inline">
        {(control) => (
          <select
            {...control}
            className={classNames(FORM_SELECT_CLASS, "w-auto text-sm")}
            value={search.contentType ?? ""}
            onChange={(event) => { search.setContentType(event.target.value === "" ? null : event.target.value); }}
          >
            <option value="">{t("search.artifacts.allTypes")}</option>
            {search.contentTypes.map((contentType) => <option key={contentType} value={contentType}>{contentType}</option>)}
          </select>
        )}
      </Field>
    </div>
  );
}
