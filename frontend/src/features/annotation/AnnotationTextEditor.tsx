import React, { useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import { PlusIcon, TrashIcon } from "@heroicons/react/24/outline";
import { getAnnotationLabelOption, labelOptionIn, type AnnotationLabelOption } from "./annotationLabels";
import {
  assignAnnotationSpanLanes,
  buildAnnotationTextSegments,
  type AnnotationEntityLike,
  type AnnotationSpanLane,
  type SpannedAnnotationEntity,
} from "./annotationSpans";
import AppButton from "../../ui/buttons/AppButton";
import IconButton from "../../ui/buttons/IconButton";
import { classNames } from "../../ui/styles/classNames";
import { clearSelection, selectedRangeIn } from "../../shared/selection/selectedRange";
import AnchoredTooltip from "../../ui/overlays/AnchoredTooltip";
import { useAnchoredTooltip } from "../../ui/overlays/useAnchoredTooltip";
import AnnotationEditControls from "./AnnotationEditControls";
import AnnotationSpanList, { AnnotationTooltipText } from "./AnnotationSpanList";
import { useTextEvidence, type EvidenceLayer } from "./textEvidence";
import {
  ANNOTATION_LABEL_FONT_PX,
  getAnnotationLabelColorStyle,
  getAnnotationLabelDisplayName,
  getTextOffsetWithinContainer,
  splitAnnotationTextSegments,
} from "./annotationLabelLayout";

export interface EditableAnnotationEntity extends AnnotationEntityLike {
  id: string;
  /** What the annotator wrote about the span: in its tooltip and the list under the text. */
  note?: string;
  /** Why the server refused the span: shown with it under the text, its label tag outlined. */
  problems?: readonly string[];
  /** A span drawn for something listed elsewhere, such as a statement beside the text: not in the list under it. */
  unlisted?: boolean;
}

interface AnnotationTextEditorProps {
  title?: string;
  text: string;
  entities: Array<SpannedAnnotationEntity<EditableAnnotationEntity>>;
  /** Read-only: the evidence drawn on the text and followed from it. */
  evidence?: EvidenceLayer;
  /** Off: the text sits on the page itself, as a document's reading view shows it, not in a box. */
  framed?: boolean;
  labelOptions?: AnnotationLabelOption[];
  /** The readable name of each label key; a key without one shows as itself. */
  labelNames?: ReadonlyMap<string, string>;
  /**
   * Off: a read-only view. Bars and label tags are then decoration, hidden from screen
   * readers, which read each span from the list under the text; only the label tag of a
   * span with a note takes focus, to show the note. Statement bars follow their evidence focus.
   */
  editable?: boolean;
  selectedId?: string | null;
  emptyText?: string;
  selectLabel: string;
  addLabel: string;
  deleteLabel: string;
  /** Names the list of the spans under the text, such as "Annotations in petition 1". */
  annotationListLabel: string;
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
  evidence,
  framed = true,
  labelOptions = [],
  labelNames,
  editable = false,
  selectedId = null,
  emptyText,
  selectLabel,
  addLabel,
  deleteLabel,
  annotationListLabel,
  onAddAnnotation,
  onUpdateAnnotationType,
  onDeleteAnnotation,
  onSelectAnnotation,
}: AnnotationTextEditorProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [pendingSelection, setPendingSelection] = useState<PendingSelection | null>(null);
  const tooltip = useAnchoredTooltip<ReadonlyArray<SpannedAnnotationEntity<EditableAnnotationEntity>>>();
  const noteIdPrefix = useId();
  const [pieces, setPieces] = useState<Array<AnnotationSpanLane<EditableAnnotationEntity>>>([]);
  const focusedBar = useRef<HTMLElement | null>(null);
  const textEvidence = useTextEvidence(editable ? undefined : evidence);
  const segments = useMemo(() => buildAnnotationTextSegments(text, entities, textEvidence.boundaries), [entities, textEvidence.boundaries, text]);
  const renderSegments = useMemo(() => splitAnnotationTextSegments(segments), [segments]);
  const nameOf = (type: string) => labelNames?.get(type) ?? type;
  const describe = (annotation: SpannedAnnotationEntity<EditableAnnotationEntity>) => `${nameOf(annotation.type)}: ${annotation.value}`;
  // A span with a note or problems has something to say: it is listed, and its tag takes focus.
  const noteIdOf = (annotation: SpannedAnnotationEntity<EditableAnnotationEntity>) =>
    annotation.note || (annotation.problems?.length ?? 0) > 0 ? `${noteIdPrefix}-note-${annotation.id}` : undefined;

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
    const container = containerRef.current;
    if (container === null) return;
    let active = true;
    let width = -1;
    const layout = () => {
      if (!active) return;
      width = container.clientWidth;
      const sources = [...container.querySelectorAll<HTMLElement>("[data-annotation-source]")];
      sources.forEach((source) => { source.style.paddingBottom = "0px"; source.style.lineHeight = ""; });
      const style = getComputedStyle(container);
      const font = `${style.fontStyle} ${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
      const labelFont = `600 ${ANNOTATION_LABEL_FONT_PX}px ${style.fontFamily}`;
      const context = document.createElement("canvas").getContext("2d");
      if (context) context.font = labelFont;
      // Padding a word changes only vertical positions. Remeasure after reserving each line's lanes.
      for (let pass = 0; pass < 2; pass++) {
        const box = container.getBoundingClientRect();
        const measured: Array<Omit<AnnotationSpanLane<EditableAnnotationEntity>, "lane">> = [];
        const sourceLines = new Map<HTMLElement, number[]>();
        for (const source of sources) {
          const range = document.createRange();
          if (source.firstChild === null) continue;
          range.selectNodeContents(source.firstChild);
          sourceLines.set(source, [...range.getClientRects()].filter((rect) => rect.width > 0).map((rect) => Math.round(rect.top - box.top)));
        }
        for (const annotation of entities) {
          const lines = new Map<number, { left: number; right: number; bottom: number }>();
          let offset = 0;
          for (const source of sources) {
            const node = source.firstChild;
            const length = node?.textContent?.length ?? 0;
            const start = Math.max(annotation.start - offset, 0);
            const end = Math.min(annotation.end - offset, length);
            if (node !== null && start < end) {
              const range = document.createRange();
              range.setStart(node, start);
              range.setEnd(node, end);
              for (const rect of range.getClientRects()) {
                if (rect.width <= 0) continue;
                const top = Math.round(rect.top - box.top);
                const previous = lines.get(top);
                lines.set(top, {
                  left: Math.min(previous?.left ?? Infinity, rect.left - box.left),
                  right: Math.max(previous?.right ?? -Infinity, rect.right - box.left),
                  bottom: Math.max(previous?.bottom ?? -Infinity, rect.bottom - box.top),
                });
              }
            }
            offset += length;
          }
          const name = labelNames?.get(annotation.type) ?? annotation.type;
          const label = annotation.unlisted ? name : getAnnotationLabelDisplayName(name, annotation.value, font, labelFont);
          const labelWidth = Math.min(Math.max(container.clientWidth, 1), (context?.measureText(label).width ?? label.length * 7) + 10);
          for (const [top, bounds] of lines) {
            const labelLeft = Math.max(0, Math.min(container.clientWidth - labelWidth, (bounds.left + bounds.right - labelWidth) / 2));
            measured.push({ annotation, top, ...bounds, label, labelLeft, labelWidth });
          }
        }
        const packed = assignAnnotationSpanLanes(measured);
        if (pass === 1) {
          const focused = document.activeElement;
          focusedBar.current = focused instanceof HTMLElement && container.contains(focused) && focused.dataset["annotationId"] !== undefined ? focused : null;
          setPieces(packed);
          break;
        }
        for (const source of sources) {
          const tops = sourceLines.get(source) ?? [];
          const lanes = packed.filter((piece) => tops.includes(piece.top));
          if (lanes.length === 0) continue;
          const reserve = (Math.max(...lanes.map((piece) => piece.lane)) + 1) * 20 + 6;
          source.style.paddingBottom = `${reserve}px`;
          // A long token can wrap inside its inline box; each internal line needs the same space.
          if (tops.length > 1) source.style.lineHeight = `${Number.parseFloat(style.lineHeight) + reserve}px`;
        }
      }
    };
    layout();
    const observer = new ResizeObserver(() => { if (container.clientWidth !== width) layout(); });
    observer.observe(container);
    void document.fonts?.ready.then(layout);
    document.fonts?.addEventListener("loadingdone", layout);
    return () => { active = false; observer.disconnect(); document.fonts?.removeEventListener("loadingdone", layout); };
  }, [entities, labelNames, renderSegments]);

  useLayoutEffect(() => {
    const previous = focusedBar.current;
    focusedBar.current = null;
    if (previous !== null && !previous.isConnected) {
      containerRef.current?.querySelector<HTMLElement>(`[data-annotation-id=${JSON.stringify(previous.dataset["annotationId"])}]`)?.focus();
    }
  }, [pieces]);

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
      (left, right) => (left.end - left.start) - (right.end - right.start)
    )[0];
    if (annotation) {
      onSelectAnnotation?.(annotation.id);
    }
  };

  const handleMouseUp = () => {
    if (!editable || !containerRef.current) {
      return;
    }

    const range = selectedRangeIn(containerRef.current);
    if (range === null) {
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
    clearSelection();
  };

  return (
    <section>
      {title ? (
        <h3 className="app-title mb-3 text-base font-semibold">{title}</h3>
      ) : null}

      <div
        ref={containerRef}
        onClick={(event) => { onSelectAnnotation?.(null); textEvidence.select(event.target); }}
        {...textEvidence.followProps}
        onMouseUp={handleMouseUp}
        className={classNames("app-text relative whitespace-pre-wrap break-words text-sm leading-8", framed ? "app-card-muted min-h-20 p-4" : "py-1")}
      >
        {segments.length > 0 ? (
          renderSegments.map((segment) => {
            const selectedAnnotation = segment.annotations.find((annotation) => annotation.id === selectedId);
            const { className: followedClass, ...followed } = textEvidence.segmentProps(segment.start);
            return (
              <span
                key={`${segment.start}-${segment.end}`}
                data-annotation-source="true"
                {...followed}
                onClick={(event) => { selectMostSpecificAnnotation(event, segment.annotations); }}
                {...(segment.annotations.length > 0 ? tooltip.hoverProps(segment.annotations) : {})}
                className={classNames(
                  !/[\r\n]/.test(segment.text) && "inline-block max-w-full align-baseline",
                  followedClass, editable && segment.annotations.length > 0 && "cursor-pointer",
                  selectedAnnotation && "rounded-sm outline outline-2 outline-blue-500",
                )}
              >{segment.text}</span>
            );
          })
        ) : (
          <span className="app-text-muted text-sm">{emptyText}</span>
        )}
        {pieces.map((piece, index) => {
          const { annotation, lane, label } = piece;
          const continuation = pieces.slice(0, index).filter((other) => other.annotation === annotation).length;
          const option = labelOptionIn(labelOptions, annotation.type);
          const mark = annotation.unlisted ? evidence?.marks.find((mark) => mark.start === annotation.start && mark.end === annotation.end && mark.label === annotation.type) : undefined;
          const keys = mark === undefined ? [] : [mark.key];
          const selected = selectedId === annotation.id || (mark !== undefined && evidence?.selected.has(mark.key));
          const highlighted = selected || (mark !== undefined && evidence?.highlighted.has(mark.key));
          const interactive = editable || mark !== undefined || noteIdOf(annotation) !== undefined;
          const content = <>
            <span aria-hidden="true" className="absolute inset-x-0 top-1/2 h-1 rounded-sm" style={{ backgroundColor: option.barColor }} />
            <span className="absolute top-0 box-border truncate rounded-sm border px-1 py-0.5 text-[11px] font-semibold leading-none shadow-sm ring-1" style={{ left: piece.labelLeft - piece.left, width: piece.labelWidth, ...getAnnotationLabelColorStyle(option) }}>{label}</span>
          </>;
          const style = { left: piece.left, width: piece.right - piece.left, top: piece.bottom + 5 + lane * 20, height: 18 };
          const className = classNames("absolute z-10 select-none appearance-none border-0 bg-transparent p-0", interactive && "cursor-pointer", highlighted && "rounded-sm outline outline-2 outline-blue-500", !highlighted && (annotation.problems?.length ?? 0) > 0 && "outline outline-2 outline-[var(--app-danger)]");
          const hover = tooltip.hoverProps([annotation]);
          if (!interactive) return <span key={`${annotation.id}-${continuation}`} aria-hidden="true" style={style} className={className} {...hover}>{content}</span>;
          return <button
            key={`${annotation.id}-${continuation}`} type="button"
            data-annotation-id={annotation.id}
            data-annotation-control={editable ? "true" : undefined}
            aria-label={describe(annotation)} aria-describedby={noteIdOf(annotation)}
            aria-pressed={mark === undefined ? undefined : Boolean(selected)}
            style={style} className={className}
            {...hover}
            {...tooltip.focusProps([annotation])}
            onFocus={(event) => { tooltip.focusProps([annotation]).onFocus(event); if (mark) evidence?.onPoint(keys); }}
            onBlur={() => { tooltip.focusProps([annotation]).onBlur(); if (mark) evidence?.onPoint(null); }}
            onMouseOver={(event) => { event.stopPropagation(); if (mark) evidence?.onPoint(keys); }}
            onMouseLeave={() => { if (mark) evidence?.onPoint(null); }}
            onClick={(event) => { event.stopPropagation(); if (mark) evidence?.onSelect(keys); else selectAnnotation(event, annotation); }}
          >{content}</button>;
        })}
      </div>
      <AnnotationSpanList entities={entities.filter((entity) => entity.unlisted !== true)} nameOf={nameOf} optionOf={(type) => labelOptionIn(labelOptions, type)} label={annotationListLabel} noteIdOf={noteIdOf} />
      {tooltip.shown === null ? null : (
        <AnchoredTooltip anchor={tooltip.shown.anchor}>
          <AnnotationTooltipText spans={tooltip.shown.content} nameOf={nameOf} />
        </AnchoredTooltip>
      )}

      {editable && selectedEntity ? (
        <AnnotationEditControls
          value={selectedEntity.value}
          type={selectedEntity.type}
          options={selectableLabelOptions}
          nameOf={nameOf}
          selectLabel={selectLabel}
          onChangeType={(type) => onUpdateAnnotationType?.(selectedEntity.id, type)}
        >
          <IconButton
            type="button"
            onClick={() => onDeleteAnnotation?.(selectedEntity.id)}
            className="app-action-link-danger h-8 w-8 shrink-0"
            title={deleteLabel}
            label={deleteLabel}
          >
            <TrashIcon className="h-4 w-4" />
          </IconButton>
        </AnnotationEditControls>
      ) : editable && pendingSelection ? (
        <AnnotationEditControls
          value={pendingSelection.value}
          type={pendingSelection.type}
          options={selectableLabelOptions}
          nameOf={nameOf}
          selectLabel={selectLabel}
          disabled={selectableLabelOptions.length === 0}
          onChangeType={(type) => { setPendingSelection((previous) => (previous ? { ...previous, type } : previous)); }}
        >
          <AppButton type="button" onClick={handleAddAnnotation} disabled={!pendingSelection.type} variant="primary" size="xs">
            <PlusIcon className="h-4 w-4" />
            {addLabel}
          </AppButton>
        </AnnotationEditControls>
      ) : null}
    </section>
  );
}
