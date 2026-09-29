import React from "react";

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
  emptyText?: string;
  size?: TableSize;
  getRowKey?: (entity: T, index: number) => React.Key;
}

const SIZE_CLASS = {
  sm: {
    cell: "px-3 py-2 text-xs",
    head: "app-table-head px-3 py-2 text-xs font-semibold",
  },
  md: {
    cell: "px-4 py-3 text-sm",
    head: "app-table-head px-4 py-3 text-sm font-semibold",
  },
} as const;

export default function EntityTable<T extends EntityRow>({
  entities,
  typeHeader,
  valueHeader,
  emptyText,
  size = "md",
  getRowKey,
}: EntityTableProps<T>) {
  if (entities.length === 0) {
    return emptyText ? <p className="app-text-muted py-4 text-sm">{emptyText}</p> : null;
  }

  const styles = SIZE_CLASS[size];
  return (
    <div className="app-table-frame">
      <table className="app-table min-w-full">
        <thead>
          <tr className="app-table-head-row">
            <th className={`${styles.head} w-1/3`}>{typeHeader}</th>
            <th className={`${styles.head} flex-1`}>{valueHeader}</th>
          </tr>
        </thead>
        <tbody>
          {entities.map((entity, index) => {
            const rowKey = getRowKey ? getRowKey(entity, index) : entity.id || index;
            return (
              <tr key={rowKey} className="app-table-row">
                <td className={`${styles.cell} app-table-cell`}>
                  <span className="app-table-text-strong">{entity.type}</span>
                </td>
                <td className={`${styles.cell} app-table-cell`}>
                  <span className="app-table-text-muted">{entity.value}</span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
