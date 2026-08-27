import React, { useMemo, useRef, useState } from "react";
import { PlusIcon, TrashIcon } from "@heroicons/react/24/outline";
import {
  ANNOTATION_LABELS,
  getAnnotationLabelOption,
} from "../../constants/annotationLabels";
import {
  AnnotationEntityLike,
  SpannedAnnotationEntity,
  buildAnnotationTextSegments,
} from "../../utils/annotationSpans";
import AppButton from "../ui/AppButton";
import IconButton from "../ui/IconButton";
import { classNames } from "../ui/classNames";
import { FORM_SELECT_CLASS } from "../ui/formStyles";

export interface EditableAnnotationEntity extends AnnotationEntityLike {
  id: string;
}

interface AnnotationTextEditorProps {
  title?: string;
  text: string;
  entities: Array<SpannedAnnotationEntity<EditableAnnotationEntity>>;
  editable?: boolean;
  selectedId?: string | null;
  emptyText?: string;
  selectLabel: string;
  addLabel: string;
  deleteLabel: string;
  onAddAnnotation?: (annotation: {
    type: string;
    value: string;
    start: number;
    end: number;
  }) => void;
  onUpdateAnnotationType?: (entityId: string, type: string) => void;
  onDeleteAnnotation?: (entityId: string) => void;
  onSelectAnnotation?: (entityId: string | null) => void;
}

interface PendingSelection {
  start: number;
  end: number;
  value: string;
  type: string;
}

function getTextOffsetWithinContainer(
  container: HTMLElement,
  targetNode: Node,
  targetOffset: number
): number | null {
  const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT);
  let offset = 0;
  let currentNode = walker.nextNode();

  while (currentNode) {
    const parentElement = currentNode.parentElement;
    const isSourceText = Boolean(parentElement?.closest("[data-annotation-source='true']"));
    if (!isSourceText) {
      currentNode = walker.nextNode();
      continue;
    }

    if (currentNode === targetNode) {
      return offset + targetOffset;
    }

    offset += currentNode.textContent?.length || 0;
    currentNode = walker.nextNode();
  }

  return null;
}

export default function AnnotationTextEditor({
  title,
  text,
  entities,
  editable = false,
  selectedId = null,
  emptyText,
  selectLabel,
  addLabel,
  deleteLabel,
  onAddAnnotation,
  onUpdateAnnotationType,
  onDeleteAnnotation,
  onSelectAnnotation,
}: AnnotationTextEditorProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [pendingSelection, setPendingSelection] = useState<PendingSelection | null>(null);
  const segments = useMemo(() => buildAnnotationTextSegments(text, entities), [entities, text]);
  const selectedEntity = entities.find((entity) => entity.id === selectedId) || null;

  const handleMouseUp = () => {
    if (!editable || !containerRef.current) {
      return;
    }

    const selection = window.getSelection();
    if (!selection || selection.isCollapsed || selection.rangeCount === 0) {
      return;
    }

    const range = selection.getRangeAt(0);
    if (
      !containerRef.current.contains(range.startContainer) ||
      !containerRef.current.contains(range.endContainer)
    ) {
      return;
    }

    const start = getTextOffsetWithinContainer(
      containerRef.current,
      range.startContainer,
      range.startOffset
    );
    const end = getTextOffsetWithinContainer(
      containerRef.current,
      range.endContainer,
      range.endOffset
    );

    if (start === null || end === null || start === end) {
      return;
    }

    const normalizedStart = Math.max(Math.min(start, end), 0);
    const normalizedEnd = Math.min(Math.max(start, end), text.length);
    const value = text.slice(normalizedStart, normalizedEnd);
    if (!value.trim()) {
      return;
    }

    setPendingSelection({
      start: normalizedStart,
      end: normalizedEnd,
      value,
      type: ANNOTATION_LABELS[0]?.name || "",
    });
    onSelectAnnotation?.(null);
  };

  const handleAddAnnotation = () => {
    if (!pendingSelection || !pendingSelection.type) {
      return;
    }

    onAddAnnotation?.(pendingSelection);
    setPendingSelection(null);
    window.getSelection()?.removeAllRanges();
  };

  const renderAnnotationLabels = (
    annotations: Array<SpannedAnnotationEntity<EditableAnnotationEntity>>
  ) =>
    annotations.map((annotation) => {
      const labelOption = getAnnotationLabelOption(annotation.type);
      return (
        <button
          key={`${annotation.id}-label`}
          type="button"
          onClick={() => onSelectAnnotation?.(annotation.id)}
          disabled={!editable}
          className={classNames(
            "inline-flex max-w-full items-center justify-center rounded-sm border px-1.5 py-0.5 text-[10px] font-semibold leading-none ring-1",
            labelOption?.colorClass || "bg-neutral-100 text-neutral-900 ring-neutral-300",
            selectedId === annotation.id && "outline outline-2 outline-offset-1 outline-blue-500",
            !editable && "cursor-default"
          )}
        >
          {annotation.type}
        </button>
      );
    });

  return (
    <section>
      {title ? (
        <h3 className="app-title mb-3 text-base font-semibold">{title}</h3>
      ) : null}

      <div
        ref={containerRef}
        onMouseUp={handleMouseUp}
        className="app-card-muted app-text min-h-20 whitespace-pre-wrap break-words p-4 text-sm leading-10"
      >
        {segments.length > 0 ? (
          segments.map((segment) => {
            const segmentIsAnnotated = segment.annotations.length > 0;
            const firstAnnotation = segment.annotations[0];
            const labelOption = firstAnnotation
              ? getAnnotationLabelOption(firstAnnotation.type)
              : undefined;
            const labelsStartingHere = segment.annotations.filter(
              (annotation) => annotation.start === segment.start
            );
            const startsRange = segment.annotations.some(
              (annotation) => annotation.start === segment.start
            );
            const endsRange = segment.annotations.some(
              (annotation) => annotation.end === segment.end
            );

            if (!segmentIsAnnotated) {
              return (
                <span key={`${segment.start}-${segment.end}`} data-annotation-source="true">
                  {segment.text}
                </span>
              );
            }

            return (
              <ruby
                key={`${segment.start}-${segment.end}`}
                className="mx-0.5 inline-ruby align-baseline"
                style={{ rubyPosition: "over" } as React.CSSProperties}
              >
                <span
                  data-annotation-source="true"
                  onClick={() => {
                    if (editable && firstAnnotation) {
                      onSelectAnnotation?.(firstAnnotation.id);
                    }
                  }}
                  className={classNames(
                    "border-b-2 border-current px-0.5 py-0.5",
                    "cursor-pointer ring-1 ring-inset",
                    startsRange && "border-l-2 rounded-l-sm",
                    endsRange && "border-r-2 rounded-r-sm",
                    labelOption?.colorClass ||
                      "bg-neutral-100 text-neutral-900 ring-neutral-300",
                    segment.annotations.some((annotation) => annotation.id === selectedId) &&
                      "outline outline-2 outline-offset-1 outline-blue-500"
                  )}
                >
                  {segment.text}
                </span>
                <rt className="select-none pb-1 text-center leading-tight">
                  {labelsStartingHere.length > 0 ? (
                    <span className="inline-flex max-w-40 flex-col items-center gap-0.5">
                      {renderAnnotationLabels(labelsStartingHere)}
                    </span>
                  ) : (
                    <span className="text-[0px]">&nbsp;</span>
                  )}
                </rt>
              </ruby>
            );
          })
        ) : (
          <span className="app-text-muted text-sm">{emptyText}</span>
        )}
      </div>

      {editable && (selectedEntity || pendingSelection) ? (
        <div className="mt-2 flex flex-wrap items-center gap-2">
          {selectedEntity ? (
            <>
              <span
                className="app-text-muted max-w-[18rem] truncate text-xs"
                title={selectedEntity.value}
              >
                {selectedEntity.value}
              </span>
              <select
                aria-label={selectLabel}
                value={selectedEntity.type}
                onChange={(event) =>
                  onUpdateAnnotationType?.(selectedEntity.id, event.target.value)
                }
                className={classNames(FORM_SELECT_CLASS, "h-8 py-1 pr-8 text-xs")}
                style={{ width: "12rem" }}
              >
                {ANNOTATION_LABELS.map((label) => (
                  <option key={label.name} value={label.name}>
                    {label.name}
                  </option>
                ))}
              </select>
              <IconButton
                type="button"
                onClick={() => onDeleteAnnotation?.(selectedEntity.id)}
                className="app-action-link-danger h-8 w-8 shrink-0"
                title={deleteLabel}
                label={deleteLabel}
              >
                <TrashIcon className="h-4 w-4" />
              </IconButton>
            </>
          ) : pendingSelection ? (
            <>
              <span
                className="app-text-muted max-w-[18rem] truncate text-xs"
                title={pendingSelection.value}
              >
                {pendingSelection.value}
              </span>
              <select
                aria-label={selectLabel}
                value={pendingSelection.type}
                onChange={(event) =>
                  setPendingSelection((previous) =>
                    previous ? { ...previous, type: event.target.value } : previous
                  )
                }
                className={classNames(FORM_SELECT_CLASS, "h-8 py-1 pr-8 text-xs")}
                style={{ width: "12rem" }}
              >
                {ANNOTATION_LABELS.map((label) => (
                  <option key={label.name} value={label.name}>
                    {label.name}
                  </option>
                ))}
              </select>
              <AppButton
                type="button"
                onClick={handleAddAnnotation}
                variant="primary"
                size="xs"
              >
                <PlusIcon className="h-4 w-4" />
                {addLabel}
              </AppButton>
            </>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
