import Field from "../../../ui/forms/Field";
import { classNames } from "../../../ui/styles/classNames";
import { FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import SearchSyntaxHelp, { type FuzzySupport } from "./SearchSyntaxHelp";

interface SearchQueryFieldProps {
  query: string;
  onQueryChange: (query: string) => void;
  fuzzy: FuzzySupport;
  /** What the field searches, read by screen readers and shown as the placeholder. */
  label: string;
}

/** A query in DMW's search syntax, with the syntax help beneath it. */
export default function SearchQueryField({ query, onQueryChange, fuzzy, label }: SearchQueryFieldProps) {
  return (
    <div className="space-y-1">
      <Field labelHidden label={label}>
        {(control) => (
          <input
            {...control}
            type="search"
            value={query}
            placeholder={label}
            className={classNames(FORM_CONTROL_CLASS, "text-sm")}
            onChange={(event) => { onQueryChange(event.target.value); }}
          />
        )}
      </Field>
      <SearchSyntaxHelp fuzzy={fuzzy} />
    </div>
  );
}
