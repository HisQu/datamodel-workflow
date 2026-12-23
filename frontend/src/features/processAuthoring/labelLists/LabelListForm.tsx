import { useCallback, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import type { LabelListContent } from "../../../api/content/authoring/processContentDecoders";
import AppButton from "../../../ui/buttons/AppButton";
import type { CommitBuilder } from "../../changeSets/changeSetChoice";
import AddToChangeSet from "../draft/AddToChangeSet";
import { incompleteLanguages } from "../draft/bilingualTexts";
import DefinitionPanel from "../draft/DefinitionPanel";
import FieldProblems from "../draft/FieldProblems";
import ItemTextFields from "../draft/ItemTextFields";
import { itemEditAt, replacingTargetOf, type ItemTarget } from "../draft/itemEdits";
import { useDefinitionCheck } from "../draft/useDefinitionCheck";
import { useUnsavedDraft } from "../draft/useUnsavedDraft";
import SimilarItemsPanel from "../similar/SimilarItemsPanel";
import Section from "../../../ui/forms/Section";
import LabelFields from "./LabelFields";
import { labelListDraft, labelListOf, newLabelRow, type LabelListDraft, type LabelRow } from "./labelListDraft";
import { FORM_AND_PANELS_CLASS } from "../shared/authoringStyles";
import { changeSetName } from "../draft/saveWording";

interface LabelListBase {
  readonly reference: string;
  readonly itemId: string;
  readonly content: LabelListContent;
}

const NEW_LABEL_LIST: LabelListContent = { kind: "label_list", name: "", description: "", labels: [] };

/**
 * The current hand-authored label-list format, checked and reviewed like an artifact, its texts in both languages side
 * by side (WD-1+3 D-9).
 */
export default function LabelListForm({ projectId, base }: { projectId: string; base: LabelListBase | null }) {
  const { t } = useTranslation();
  const stored = base?.content ?? NEW_LABEL_LIST;
  const [opened] = useState(() => labelListDraft(stored));
  const [draft, setDraft] = useState<LabelListDraft>(opened);
  // Untouched, it is the stored list itself, so a save finds nothing to change.
  const content = useMemo(() => (draft === opened ? opened.list : labelListOf(draft)), [draft, opened]);
  const setRows = (rows: readonly LabelRow[]) => {
    setDraft({ ...draft, rows });
  };
  const [target] = useState<ItemTarget>(() => replacingTargetOf(base));

  const { connectSaver, markSaved } = useUnsavedDraft(content);
  const check = useDefinitionCheck(projectId, content, base === null ? null : target.itemId);
  const commits = useCallback(
    (): readonly CommitBuilder[] => [async (head) => [await itemEditAt(projectId, head, target, content)]],
    [projectId, target, content],
  );
  const move = (index: number, offset: number) => {
    const rows = [...draft.rows];
    rows.splice(index + offset, 0, ...rows.splice(index, 1));
    setRows(rows);
  };

  return (
    <div className={FORM_AND_PANELS_CLASS}>
      <div className="space-y-4">
        <Section title={t("authoring.labelList.about")}>
          <ItemTextFields
            item={content}
            nameLabel={t("authoring.labelList.name")}
            descriptionLabel={t("authoring.labelList.description")}
            check={check}
            onChange={(list) => {
              setDraft({ ...draft, list });
            }}
          />
        </Section>
        <Section title={t("authoring.labelList.labels")}>
          <FieldProblems check={check} path="labels" />
          {draft.rows.map((row, index) => (
            <LabelFields
              key={row.id}
              row={row}
              index={index}
              count={draft.rows.length}
              check={check}
              onChange={(updated) => {
                setRows(draft.rows.map((entry) => (entry.id === row.id ? updated : entry)));
              }}
              onMove={(offset) => {
                move(index, offset);
              }}
              onRemove={() => {
                setRows(draft.rows.filter((entry) => entry.id !== row.id));
              }}
            />
          ))}
          <AppButton
            variant="secondary"
            size="sm"
            onClick={() => {
              setRows([...draft.rows, newLabelRow()]);
            }}
          >
            {t("authoring.labelList.addLabel")}
          </AppButton>
        </Section>
      </div>
      <div className="space-y-4">
        <SimilarItemsPanel
          projectId={projectId}
          kind="label_list"
          name={content.name}
          description={content.description}
          excludeItemId={base?.itemId}
        />
        <DefinitionPanel content={content} base={base?.content ?? null} check={check} />
        <AddToChangeSet
          ref={connectSaver}
          projectId={projectId}
          defaultTitle={t(base === null ? "authoring.labelList.addTitle" : "authoring.labelList.editTitle", {
            name: changeSetName(t, content.name),
          })}
          commits={commits}
          blockedBy={
            check.status !== "checked" || check.problems.length > 0
              ? t("authoring.labelList.blocked")
              : incompleteLanguages(content.translations).length > 0
                ? t("authoring.bilingual.blocked")
                : null
          }
          onSaved={markSaved}
        />
      </div>
    </div>
  );
}
