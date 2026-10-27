import { useTranslation } from "react-i18next";
import CopyReference from "../../../ui/content/CopyReference";
import DefinitionListItem from "../../../ui/layout/DefinitionListItem";

export interface ExactReference {
  /** What the reference is of, such as "Workflow". */
  readonly term: string;
  /** `<item id>@<blob>` or `<collection id>@<commit>`. */
  readonly value: string;
}

/**
 * The exact versions behind labels, collapsed under Details and copyable: for whoever cites
 * or reproduces, never the main text (ADR-0033 D1, F29).
 */
export default function ExactReferences({ references }: { references: readonly ExactReference[] }) {
  const { t } = useTranslation();
  if (references.length === 0) return null;
  return (
    <details>
      <summary className="app-text-muted cursor-pointer text-[11px]">{t("versions.exactReferences")}</summary>
      <dl className="mt-1 space-y-1">
        {references.map((reference) => (
          <DefinitionListItem key={`${reference.term}-${reference.value}`} term={reference.term} valueClassName="flex items-start gap-1 break-all font-mono">
            <span>{reference.value}</span>
            <CopyReference value={reference.value} />
          </DefinitionListItem>
        ))}
      </dl>
    </details>
  );
}
