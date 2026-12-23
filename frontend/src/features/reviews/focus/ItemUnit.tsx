import { WorkspaceLink } from "../../../shell/workspace";
import { useTranslation } from "react-i18next";
import type { ItemChange, Review } from "../../../api/content/reviewDecoders";
import { appPaths } from "../../../shared/routing/appPaths";
import { FIELD_DIFF_KINDS } from "../diff/definitionKinds";
import LabelListUnit from "../labels/LabelListUnit";
import QuestionFold from "../questions/QuestionFold";
import QuestionUnit from "../questions/QuestionUnit";
import { changedTextFields } from "../diff/textFields";
import DefinitionDiff from "../page/DefinitionDiff";
import TextFieldDiffs from "../page/TextFieldDiffs";
import TripleList from "../page/TripleList";
import ChangedTermsTree from "../diff/ChangedTermsTree";
import Chip from "../../../ui/feedback/Chip";
import { itemKindText } from "../../workflows/inputCards/typeWords";
import { useReviewTermNames } from "../conflicts/conflictTermNames";

/** What the review page lets a unit change: the change set's content where `canEdit`, and the reload after a write. */
export interface ItemEdits {
  readonly canEdit: boolean;
  readonly onChanged: () => void;
}

/** An item's change in the outline's words (P-E), which name a file's modification a change. */
const CHANGE_WORD: Readonly<Record<ItemChange["change"], "added" | "changed" | "removed">> = {
  added: "added",
  modified: "changed",
  removed: "removed",
};

/** A shown-only unit writes nothing, so nothing reloads. */
const NO_CHANGE = () => undefined;

/**
 * A changed item that is not split into terms (CU-3): its triples in plain language for
 * shapes, a module's statements about no named term, and examples; the kind's own diff of
 * fields for prompts, steps, Workflows, tools and skills; a label list as its labels and the
 * decisions it needs (CU-4); a question as people read it (`QuestionUnit`), with its fold (D6). Without `edits` it
 * only shows, as where a step of the Run shows the change set: no fold, no label decision.
 */
export default function ItemUnit({
  item,
  review,
  edits,
}: {
  item: ItemChange;
  review: Review;
  edits: ItemEdits | null;
}) {
  const { t } = useTranslation();
  const canEdit = edits?.canEdit ?? false;
  const onChanged = edits?.onChanged ?? NO_CHANGE;
  const labels = useReviewTermNames(review);
  const textFields = changedTextFields(item);
  return (
    <div className="space-y-3">
      {/* The change beside the kind, the name on its own line as written: run into one sentence, "Adds" read as part of a question (#235). */}
      <div className="space-y-1">
        <p className="flex flex-wrap gap-2">
          <Chip>{itemKindText(item.kind, t)}</Chip>
          {/* The project's own version of a library item changes that item, though its file is new (D7). */}
          <Chip>
            {t(`reviews.curation.changes.${item.librarySource === null ? CHANGE_WORD[item.change] : "changed"}`)}
          </Chip>
        </p>
        <p className="text-base [overflow-wrap:anywhere]">{item.name}</p>
      </div>
      {item.triples !== null && item.kind === "ontology_module" ? (
        <ChangedTermsTree review={review} triples={item.triples} labels={labels} />
      ) : item.triples !== null ? (
        <>
          <TripleList
            title={t("reviews.item.added", { count: item.triples.addedCount })}
            lines={item.triples.added}
            labels={labels}
            tone="added"
          />
          <TripleList
            title={t("reviews.item.removed", { count: item.triples.removedCount })}
            lines={item.triples.removed}
            labels={labels}
            tone="removed"
          />
        </>
      ) : (
        <>
          {item.kind === "competency_question" ? <QuestionUnit item={item} review={review} /> : null}
          {/* The fields' names are the item's file format, under the technical details (usability round 6, P1). */}
          <details className="text-sm">
            <summary className="app-text-muted cursor-pointer text-xs">{t("reviews.curation.technical")}</summary>
            <p>{t("reviews.item.changedFields", { fields: (item.changedFields ?? []).join(", ") || "—" })}</p>
          </details>
          {textFields.length > 0 ? <TextFieldDiffs item={item} fields={textFields} /> : null}
          {item.kind === "label_list" ? (
            <LabelListUnit item={item} review={review} canEdit={canEdit} onChanged={onChanged} />
          ) : null}
          {FIELD_DIFF_KINDS.has(item.kind) && item.kind !== "label_list" ? <DefinitionDiff item={item} /> : null}
        </>
      )}
      {item.kind === "competency_question" && edits !== null ? (
        <QuestionFold item={item} review={review} onChanged={onChanged} />
      ) : null}
      <p className="flex flex-wrap items-center gap-3 text-xs">
        {item.newReference !== null ? (
          <WorkspaceLink route={appPaths.item(item.newReference)} className="app-link underline">
            {/* Once merged, the proposed version is the project's version (14 Dec image check). */}
            {review.changeSet.state === "merged" ? t("reviews.item.openMerged") : t("reviews.item.openNew")}
          </WorkspaceLink>
        ) : null}
        {item.oldReference !== null ? (
          <WorkspaceLink route={appPaths.item(item.oldReference)} className="app-link underline">
            {t("reviews.item.openOld")}
          </WorkspaceLink>
        ) : null}
      </p>
    </div>
  );
}
