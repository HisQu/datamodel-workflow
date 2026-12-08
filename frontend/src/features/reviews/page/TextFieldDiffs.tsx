import { useTranslation } from "react-i18next";
import type { ItemChange } from "../../../api/content/reviewDecoders";
import { comparedVersions } from "../diff/comparedVersions";
import { useItemVersionPair } from "../../items/changes/useItemVersionPair";
import SourceDiff from "../../../ui/content/source/SourceDiff";
import { definitionFieldText } from "../diff/textFields";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { ANNOTATION_SET_SCHEMA } from "../../../api/content/documentAnnotationsApi";
import { decodeArtifactContent } from "../../../api/content/authoring/processContentDecoders";
import { ArtifactContentView } from "../../items";

/**
 * The changed text fields of a prompt, skill or artifact as line diffs between the previous
 * and the proposed version. An added item diffs against nothing, a removed one to nothing.
 * An annotation set reads as people read it everywhere else, its text with the spans and their
 * labels (`ArtifactContentView`), never as its stored JSON (#239: "a dump from the Database").
 */
export default function TextFieldDiffs({ item, fields }: { item: ItemChange; fields: readonly string[] }) {
  const { t } = useTranslation();
  const { state, reload } = useItemVersionPair(comparedVersions(item));
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("reviews.item.loadingText")} onRetry={reload} compact />;
  const { before: oldVersion, after: newVersion } = state.value;
  const shown = (newVersion ?? oldVersion)?.definition ?? null;
  if (item.kind === "artifact" && shown?.["schema"] === ANNOTATION_SET_SCHEMA) {
    // A changed set shows both versions, so a removed span or a changed label is seen (Sol r1).
    const [before, after] = [oldVersion?.definition ?? null, newVersion?.definition ?? null];
    const sides = before && after ? ([["before", before], ["after", after]] as const) : null;
    if (sides === null) return <ArtifactContentView artifact={decodeArtifactContent(shown)} currentBoard={null} />;
    return (
      <div className="space-y-2">
        {sides.map(([side, definition]) => (
          <div key={side}>
            <h4 className="app-subsection-title text-sm">{t(`reviews.curation.${side}`)}</h4>
            <ArtifactContentView artifact={decodeArtifactContent(definition)} currentBoard={null} />
          </div>
        ))}
      </div>
    );
  }
  return (
    <div className="space-y-2">
      {fields.map((field) => {
        const label = t(`reviews.item.textFields.${field}`);
        return (
          <div key={field}>
            <h4 className="app-subsection-title text-sm">{label}</h4>
            <SourceDiff
              label={label}
              language="markdown"
              original={definitionFieldText(oldVersion?.definition ?? null, field)}
              modified={definitionFieldText(newVersion?.definition ?? null, field)}
              presentation="full"
            />
          </div>
        );
      })}
    </div>
  );
}
