import React, { useLayoutEffect, useMemo, useRef, useState } from "react";
import { PlusIcon, TrashIcon } from "@heroicons/react/24/outline";
import { getAnnotationLabelOption, type AnnotationLabelOption } from "./annotationLabels";
import {
  assignAnnotationSpanLanes,
  buildAnnotationTextSegments,
  type AnnotationEntityLike,
  type SpannedAnnotationEntity,
} from "./annotationSpans";
import AppButton from "../../ui/buttons/AppButton";
import IconButton from "../../ui/buttons/IconButton";
import { classNames } from "../../ui/styles/classNames";
import { FORM_SELECT_CLASS } from "../../ui/styles/formStyles";
import {
  ANNOTATION_LANE_GAP_REM,
  ANNOTATION_LANE_OFFSET_REM,
  ANNOTATION_LANE_PADDING_REM,
  getAnnotationLabelAnchorPercent,
  getAnnotationLabelColorStyle,
  getAnnotationLabelDisplayName,
  getAnnotationLabelMaxWidth,
  getTextOffsetWithinContainer,
  getVisualCenterOffset,
  splitAnnotationTextSegments,
} from "./annotationLabelLayout";

export interface EditableAnnotationEntity extends AnnotationEntityLike {
  id: string;
}

interface AnnotationTextEditorProps {
  title?: string;
  text: string;
  entities: Array<SpannedAnnotationEntity<EditableAnnotationEntity>>;
  labelOptions?: AnnotationLabelOption[];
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


export default function AnnotationTextEditor({
  title,
  text,
  entities,
  labelOptions = [],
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
  const [annotationFont, setAnnotationFont] = useState("");
  const [annotationLabelFont, setAnnotationLabelFont] = useState("");
  const segments = useMemo(() => buildAnnotationTextSegments(text, entities), [entities, text]);
  const renderSegments = useMemo(() => splitAnnotationTextSegments(segments), [segments]);
  const annotationLanes = useMemo(() => assignAnnotationSpanLanes(entities), [entities]);
  const laneByAnnotation = useMemo(
    () =>
      new Map(annotationLanes.map(({ annotation, lane }) => [annotation, lane] as const)),
    [annotationLanes]
  );
  const labelAnchorByAnnotation = useMemo(
    () =>
      new Map(
        entities.map(
          (annotation) =>
            [
              annotation,
              getVisualCenterOffset(text.slice(annotation.start, annotation.end), annotationFont),
            ] as const
        )
      ),
    [annotationFont, entities, text]
  );
  const maxLane = annotationLanes.reduce((maximum, { lane }) => Math.max(maximum, lane), 0);
  const selectedEntity = entities.find((entity) => entity.id === selectedId) || null;
  const selectableLabelOptions = useMemo(() => {
    const names = new Set<string>();
    const options: AnnotationLabelOption[] = [];

    // add all labels from github-fetched label list
    labelOptions.forEach((labelOption) => {
      if (names.has(labelOption.name)) {
        return;
      }
      names.add(labelOption.name);
      options.push(labelOption);
    });

    // also add the label of the currently selected entity and pending selection, if they are not already in the list, so that they can be displayed in the dropdown even if they are deprecated
    [selectedEntity?.type, pendingSelection?.type].forEach((labelName) => {
      if (!labelName || names.has(labelName)) {
        return;
      }
      names.add(labelName);
      options.unshift(getAnnotationLabelOption(labelName));
    });

    return options;
  }, [labelOptions, pendingSelection?.type, selectedEntity?.type]);

  useLayoutEffect(() => {
    if (!containerRef.current) {
      return;
    }

    const style = window.getComputedStyle(containerRef.current);
    const nextFont = `${style.fontStyle} ${style.fontVariant} ${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
    const nextLabelFont = `${style.fontStyle} ${style.fontVariant} 600 9px ${style.fontFamily}`;
    setAnnotationFont(nextFont);
    setAnnotationLabelFont(nextLabelFont);
  }, []);

  const defaultLabelName = labelOptions[0]?.name;
  if (defaultLabelName && pendingSelection && !pendingSelection.type) {
    setPendingSelection({ ...pendingSelection, type: defaultLabelName });
  }

  const selectAnnotation = (
    event: React.MouseEvent,
    annotation: SpannedAnnotationEntity<EditableAnnotationEntity>
  ) => {
    event.stopPropagation();
    if (editable) {
      onSelectAnnotation?.(annotation.id);
    }
  };

  const selectMostSpecificAnnotation = (
    event: React.MouseEvent,
    annotations: Array<SpannedAnnotationEntity<EditableAnnotationEntity>>
  ) => {
    if (!editable || annotations.length === 0) {
      return;
    }

    event.stopPropagation();
    const annotation = [...annotations].sort(
      (left, right) => (laneByAnnotation.get(right) || 0) - (laneByAnnotation.get(left) || 0)
    )[0];
    if (annotation) {
      onSelectAnnotation?.(annotation.id);
    }
  };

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
      type: labelOptions[0]?.name || "",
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

  const renderAnnotationLabel = (
    annotation: SpannedAnnotationEntity<EditableAnnotationEntity>,
    lane: number,
    anchorPercent: number
  ) => {
    const labelOption = getAnnotationLabelOption(annotation.type);
    const displayName = getAnnotationLabelDisplayName(
      annotation.type,
      annotation.value,
      annotationFont,
      annotationLabelFont
    );
    return (
      <button
        key={`${annotation.id}-label`}
        type="button"
        data-annotation-control="true"
        title={annotation.type}
        onClick={(event) => { selectAnnotation(event, annotation); }}
        disabled={!editable}
        style={{
          left: `${anchorPercent}%`,
          top: `${ANNOTATION_LANE_OFFSET_REM + lane * ANNOTATION_LANE_GAP_REM - 0.55}rem`,
          maxWidth: getAnnotationLabelMaxWidth(annotation.value, annotationFont),
          ...getAnnotationLabelColorStyle(labelOption),
        }}
        className={classNames(
          "absolute z-10 box-border inline-flex min-w-0 -translate-x-1/2 items-center justify-center truncate rounded-sm border px-0.5 py-0.5 text-[9px] font-semibold leading-none shadow-sm ring-1",
          selectedId === annotation.id && "outline outline-2 outline-offset-1 outline-blue-500",
          !editable && "cursor-default"
        )}
      >
        {displayName}
      </button>
    );
  };

  return (
    <section>
      {title ? (
        <h3 className="app-title mb-3 text-base font-semibold">{title}</h3>
      ) : null}

      <div
        ref={containerRef}
        onClick={() => onSelectAnnotation?.(null)}
        onMouseUp={handleMouseUp}
        className="app-card-muted app-text min-h-20 whitespace-pre-wrap break-words p-4 text-sm leading-8"
      >
        {segments.length > 0 ? (
          renderSegments.map((segment) => {
            const segmentIsAnnotated = segment.annotations.length > 0;
            const segmentCanShowBars = segmentIsAnnotated && !/[\r\n]/.test(segment.text);
            const labelAnchors = segment.annotations
              .map((annotation) => ({
                annotation,
                anchorPercent: getAnnotationLabelAnchorPercent(
                  annotation,
                  segment,
                  labelAnchorByAnnotation.get(annotation) || 0,
                  annotationFont
                ),
              }))
              .filter(
                (
                  anchor
                ): anchor is {
                  annotation: SpannedAnnotationEntity<EditableAnnotationEntity>;
                  anchorPercent: number;
                } => anchor.anchorPercent !== null
              );
            const selectedAnnotation = segment.annotations.find(
              (annotation) => annotation.id === selectedId
            );
            const selectedLabelOption = selectedAnnotation
              ? getAnnotationLabelOption(selectedAnnotation.type)
              : undefined;

            if (!segmentCanShowBars) {
              return (
                <span key={`${segment.start}-${segment.end}`} data-annotation-source="true">
                  {segment.text}
                </span>
              );
            }

            return (
              <span
                key={`${segment.start}-${segment.end}`}
                className="relative inline-block align-baseline"
                style={{
                  paddingBottom: `${ANNOTATION_LANE_PADDING_REM + maxLane * ANNOTATION_LANE_GAP_REM}rem`,
                }}
              >
                <span
                  data-annotation-source="true"
                  onClick={(event) => { selectMostSpecificAnnotation(event, segment.annotations); }}
                  className={classNames(
                    "relative z-0 px-0.5 py-0.5",
                    editable && "cursor-pointer",
                    selectedAnnotation &&
                      "rounded-sm ring-1 ring-inset outline outline-2 outline-offset-1 outline-blue-500",
                  )}
                  style={
                    selectedLabelOption
                      ? getAnnotationLabelColorStyle(selectedLabelOption)
                      : undefined
                  }
                >
                  {segment.text}
                </span>
                {segment.annotations.map((annotation) => {
                  const lane = laneByAnnotation.get(annotation) || 0;
                  const labelOption = getAnnotationLabelOption(annotation.type);
                  const startsRange = annotation.start === segment.start;
                  const endsRange = annotation.end === segment.end;
                  const selected = annotation.id === selectedId;

                  return (
                    <button
                      key={`${annotation.id}-bar`}
                      type="button"
                      data-annotation-control="true"
                      aria-label={annotation.type}
                      disabled={!editable}
                      onClick={(event) => { selectAnnotation(event, annotation); }}
                      /**
                       * Vertically stack the annotation bars based on their assigned lane, with a fixed offset for the first lane and a gap between subsequent lanes. The top position is calculated in rem units to ensure consistent spacing
                       */
                      style={{
                        top: `${ANNOTATION_LANE_OFFSET_REM + lane * ANNOTATION_LANE_GAP_REM}rem`,
                        backgroundColor: labelOption.barColor,
                      }}
                      className={classNames(
                        "absolute -left-px z-0 w-[calc(100%+2px)] -translate-y-1/2 appearance-none border-0 p-0",
                        selected ? "h-1.5 rounded-sm" : "h-1 rounded-[2px]",
                        startsRange && "rounded-l-sm",
                        endsRange && "rounded-r-sm",
                        selected && "shadow-sm ring-1 ring-blue-500",
                        editable ? "cursor-pointer" : "cursor-default"
                      )}
                    />
                  );
                })}
                {labelAnchors.map(({ annotation, anchorPercent }) =>
                  renderAnnotationLabel(
                    annotation,
                    laneByAnnotation.get(annotation) || 0,
                    anchorPercent
                  )
                )}
              </span>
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
                {selectableLabelOptions.map((label) => (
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
                disabled={selectableLabelOptions.length === 0}
                onChange={(event) => { setPendingSelection((previous) =>
                    previous ? { ...previous, type: event.target.value } : previous
                  ); }
                }
                className={classNames(FORM_SELECT_CLASS, "h-8 py-1 pr-8 text-xs")}
                style={{ width: "12rem" }}
              >
                {selectableLabelOptions.map((label) => (
                  <option key={label.name} value={label.name}>
                    {label.name}
                  </option>
                ))}
              </select>
              <AppButton
                type="button"
                onClick={handleAddAnnotation}
                disabled={!pendingSelection.type}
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
