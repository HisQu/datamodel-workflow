import React from "react";
import { PencilIcon, TrashIcon } from "@heroicons/react/24/outline";
import AppButton from "../buttons/AppButton";
import IconButton from "../buttons/IconButton";
import { classNames } from "../styles/classNames";

export interface EntityRow {
  id?: string;
  type: string;
  value: string;
}

type TableSize = "sm" | "md";

interface EntityTableProps<T extends EntityRow> {
  entities: T[];
  typeHeader: string;
  valueHeader: string;
  actionHeader?: string;
  emptyText?: string;
  size?: TableSize;
  getRowKey?: (entity: T, index: number) => React.Key;
  editingId?: string | null;
  editingType?: string;
  editingValue?: string;
  onEditingTypeChange?: (nextValue: string) => void;
  onEditingValueChange?: (nextValue: string) => void;
  onSaveEdit?: (entity: T) => void;
  onCancelEdit?: () => void;
  onEdit?: (entity: T) => void;
  onDelete?: (entity: T) => void;
  saveLabel: string;
  cancelLabel: string;
  editLabel: string;
  deleteLabel: string;
}

const SIZE_CLASS = {
  sm: {
    cell: "px-3 py-2 text-xs",
    head: "app-table-head px-3 py-2 text-xs font-semibold",
    input: "app-input app-input-compact w-full text-xs",
    icon: "h-3 w-3",
  },
  md: {
    cell: "px-4 py-3 text-sm",
    head: "app-table-head px-4 py-3 text-sm font-semibold",
    input: "app-input w-full text-sm",
    icon: "h-4 w-4",
  },
} as const;

export default function EntityTable<T extends EntityRow>({
  entities,
  typeHeader,
  valueHeader,
  actionHeader,
  emptyText,
  size = "md",
  getRowKey,
  editingId = null,
  editingType = "",
  editingValue = "",
  onEditingTypeChange,
  onEditingValueChange,
  onSaveEdit,
  onCancelEdit,
  onEdit,
  onDelete,
  saveLabel,
  cancelLabel,
  editLabel,
  deleteLabel,
}: EntityTableProps<T>) {
  if (entities.length === 0) {
    return emptyText ? <p className="app-text-muted py-4 text-sm">{emptyText}</p> : null;
  }

  const styles = SIZE_CLASS[size];
  const hasActions = Boolean(actionHeader || onEdit || onDelete || onSaveEdit);

  return (
    <div className="app-table-frame">
      <table className="app-table min-w-full">
        <thead>
          <tr className="app-table-head-row">
            <th className={`${styles.head} w-1/3`}>{typeHeader}</th>
            <th className={`${styles.head} flex-1`}>{valueHeader}</th>
            {hasActions ? <th className={`${styles.head} w-20`}>{actionHeader}</th> : null}
          </tr>
        </thead>
        <tbody>
          {entities.map((entity, index) => {
            const rowKey = getRowKey ? getRowKey(entity, index) : entity.id || index;
            const rowIsEditing = editingId !== null && entity.id === editingId;
            return (
              <tr key={rowKey} className={classNames("app-table-row", rowIsEditing && "app-table-row-editing")}>
                <td className={`${styles.cell} app-table-cell`}>
                  {rowIsEditing && onEditingTypeChange ? (
                    <input
                      type="text"
                      value={editingType}
                      onChange={(event) => {
                        onEditingTypeChange(event.target.value);
                      }}
                      className={styles.input}
                    />
                  ) : (
                    <span className="app-table-text-strong">{entity.type}</span>
                  )}
                </td>
                <td className={`${styles.cell} app-table-cell`}>
                  {rowIsEditing && onEditingValueChange ? (
                    <input
                      type="text"
                      value={editingValue}
                      onChange={(event) => {
                        onEditingValueChange(event.target.value);
                      }}
                      className={styles.input}
                    />
                  ) : (
                    <span className="app-table-text-muted">{entity.value}</span>
                  )}
                </td>
                {hasActions ? (
                  <td className={`${styles.cell} app-table-cell`}>
                    <div className="flex items-center gap-2">
                      {rowIsEditing && onSaveEdit ? (
                        <>
                          <AppButton
                            type="button"
                            size="xs"
                            variant="primary"
                            onClick={() => {
                              onSaveEdit(entity);
                            }}
                          >
                            {saveLabel}
                          </AppButton>
                          {onCancelEdit ? (
                            <AppButton type="button" size="xs" variant="ghost" onClick={onCancelEdit}>
                              {cancelLabel}
                            </AppButton>
                          ) : null}
                        </>
                      ) : (
                        <>
                          {onEdit ? (
                            <IconButton
                              type="button"
                              onClick={() => {
                                onEdit(entity);
                              }}
                              className="app-action-link-muted"
                              title={editLabel}
                              label={editLabel}
                            >
                              <PencilIcon className={styles.icon} />
                            </IconButton>
                          ) : null}
                          {onDelete ? (
                            <IconButton
                              type="button"
                              onClick={() => {
                                onDelete(entity);
                              }}
                              className="app-action-link-danger"
                              title={deleteLabel}
                              label={deleteLabel}
                            >
                              <TrashIcon className={styles.icon} />
                            </IconButton>
                          ) : null}
                        </>
                      )}
                    </div>
                  </td>
                ) : null}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
