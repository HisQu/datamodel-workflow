import { useState } from "react";
import { useTranslation } from "react-i18next";
import { ItemReferenceName } from "../../items";
import ExpandableSection from "../../../ui/layout/ExpandableSection";
import { labelOf, useVersionLabels } from "../../versions";

/**
 * The instruction files a document's extraction was given (a guide, a skill), each opening beside the document in the
 * version it was given then. DMW records what the agent was given, not which rule it applied, and the words say so.
 */
export default function InstructionLinks({
  projectId,
  references,
}: {
  readonly projectId: string;
  readonly references: readonly string[];
}) {
  const { t } = useTranslation();
  const [shown, setShown] = useState(false);
  if (references.length === 0) return null;
  const [only, ...more] = references;
  if (only !== undefined && more.length === 0)
    return (
      <div className="text-sm">
        <span className="app-text-muted">{t("data.readingRounds.givenOne")}</span>{" "}
        <File projectId={projectId} reference={only} />
      </div>
    );
  return (
    <ExpandableSection
      title={t("data.readingRounds.given", { count: references.length })}
      expanded={shown}
      onToggle={() => {
        setShown(!shown);
      }}
    >
      <ul className="space-y-1 text-sm">
        {references.map((reference) => (
          <li key={reference}>
            <File projectId={projectId} reference={reference} />
          </li>
        ))}
      </ul>
    </ExpandableSection>
  );
}

/** One file by name and version. Each asks for its own label: a file the round's project neither holds nor pins has
 * none there, and must not cost the others theirs. */
function File({ projectId, reference }: { readonly projectId: string; readonly reference: string }) {
  const labels = useVersionLabels(projectId, { itemVersions: [reference], collectionVersions: [] });
  const version = labelOf(labels, reference)?.version;
  return (
    <>
      <ItemReferenceName reference={reference} showVersion={false} placement="beside" />
      {version == null ? null : <span className="app-text-muted"> {version}</span>}
    </>
  );
}
