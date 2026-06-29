import React from "react";
import { PlusIcon } from "@heroicons/react/24/outline";
import EntityTable, { EntityRow } from "../ui/EntityTable";
import AppButton from "../ui/AppButton";

interface AnnotationEntityEditorSectionProps {
  headerEntities: EntityRow[];
  subentryEntries: Array<[string, EntityRow[]]>;
  headerText?: string;
  subentryTexts?: Record<string, string>;
  editingId: string | null;
  editingType: string;
  editingValue: string;
  onEditingTypeChange: (value: string) => void;
  onEditingValueChange: (value: string) => void;
  onAddHeaderEntity: () => void;
  onAddSubentryEntity: (subentryKey: string) => void;
  onSaveHeaderEdit: () => void;
  onSaveSubentryEdit: (subentryKey: string) => void;
  onCancelEdit: () => void;
  onEditEntity: (entity: EntityRow) => void;
  onDeleteHeaderEntity: (entityId?: string) => void;
  onDeleteSubentryEntity: (subentryKey: string, entityId?: string) => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}

export default function AnnotationEntityEditorSection({
  headerEntities,
  subentryEntries,
  headerText,
  subentryTexts,
  editingId,
  editingType,
  editingValue,
  onEditingTypeChange,
  onEditingValueChange,
  onAddHeaderEntity,
  onAddSubentryEntity,
  onSaveHeaderEdit,
  onSaveSubentryEdit,
  onCancelEdit,
  onEditEntity,
  onDeleteHeaderEntity,
  onDeleteSubentryEntity,
  t,
}: AnnotationEntityEditorSectionProps) {
  const subentryTextKeys = Object.keys(subentryTexts || {});
  const subentryEntityKeys = subentryEntries.map(([key]) => key);
  const subentryKeys = Array.from(new Set([...subentryTextKeys, ...subentryEntityKeys])).sort(
    (left, right) => Number.parseInt(left, 10) - Number.parseInt(right, 10)
  );
  const entitiesBySubentry = Object.fromEntries(subentryEntries);

  return (
    <>
      <section>
        <div className="mb-3 flex items-center justify-between">
          <h3 className="app-title text-base font-semibold">{t("annotationReview.headerEntities")}</h3>
          <AppButton
            type="button"
            onClick={onAddHeaderEntity}
            variant="primary"
            size="sm"
            className="inline-flex items-center gap-1"
          >
            <PlusIcon className="h-4 w-4" />
            {t("annotationReview.addEntity")}
          </AppButton>
        </div>

        {headerText ? (
          <div className="app-card-muted mb-4 p-4">
            <p className="app-text whitespace-pre-wrap break-words text-sm leading-relaxed">{headerText}</p>
          </div>
        ) : null}

        <EntityTable
          entities={headerEntities}
          typeHeader={t("annotationReview.type")}
          valueHeader={t("annotationReview.value")}
          actionHeader={t("annotationReview.action")}
          emptyText={t("annotationReview.noHeaderEntities")}
          editingId={editingId}
          editingType={editingType}
          editingValue={editingValue}
          onEditingTypeChange={onEditingTypeChange}
          onEditingValueChange={onEditingValueChange}
          onSaveEdit={onSaveHeaderEdit}
          onCancelEdit={onCancelEdit}
          onEdit={onEditEntity}
          onDelete={(entity) => onDeleteHeaderEntity(entity.id)}
          saveLabel={t("annotationReview.save")}
          cancelLabel={t("common.cancel")}
          editLabel={t("annotationReview.edit")}
          deleteLabel={t("annotationReview.delete")}
        />
      </section>

      {subentryKeys.length > 0 ? (
        <section>
          <h3 className="app-title mb-3 text-base font-semibold">{t("annotationReview.subentryEntities")}</h3>
          <div className="space-y-4">
            {subentryKeys.map((subentryKey) => {
              const entities = entitiesBySubentry[subentryKey] || [];
              return (
              <div key={subentryKey} className="app-card p-4">
                <div className="mb-3 flex items-center justify-between">
                  <h4 className="app-title text-sm font-semibold">
                    {t("annotationReview.subentry", { key: subentryKey })}
                  </h4>
                  <AppButton
                    type="button"
                    onClick={() => onAddSubentryEntity(subentryKey)}
                    variant="primary"
                    size="xs"
                    className="inline-flex items-center gap-1"
                  >
                    <PlusIcon className="h-3 w-3" />
                    {t("annotationReview.add")}
                  </AppButton>
                </div>

                {subentryTexts?.[subentryKey] ? (
                  <div className="app-card-muted mb-4 p-3">
                    <p className="app-text whitespace-pre-wrap break-words text-sm leading-relaxed">
                      {subentryTexts[subentryKey]}
                    </p>
                  </div>
                ) : null}

                <EntityTable
                  entities={entities}
                  typeHeader={t("annotationReview.type")}
                  valueHeader={t("annotationReview.value")}
                  actionHeader={t("annotationReview.action")}
                  emptyText={t("annotationReview.noEntities")}
                  size="sm"
                  editingId={editingId}
                  editingType={editingType}
                  editingValue={editingValue}
                  onEditingTypeChange={onEditingTypeChange}
                  onEditingValueChange={onEditingValueChange}
                  onSaveEdit={() => onSaveSubentryEdit(subentryKey)}
                  onCancelEdit={onCancelEdit}
                  onEdit={onEditEntity}
                  onDelete={(entity) => onDeleteSubentryEntity(subentryKey, entity.id)}
                  saveLabel={t("annotationReview.save")}
                  editLabel={t("annotationReview.edit")}
                  deleteLabel={t("annotationReview.delete")}
                />
              </div>
            );
            })}
          </div>
        </section>
      ) : null}
    </>
  );
}
