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
import TextArea from "../../ui/forms/TextArea";
import { FORM_COMPACT_CONTROL_CLASS } from "../../ui/styles/formStyles";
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
  chipWidth,
  getTextOffsetWithinContainer,
  markColorStyle,
  splitAnnotationTextSegments,
} from "./annotationLabelLayout";

/** A mark's lane: its 20 px strip and 2 px between lanes, as Daniel's viewer stacks them. */
const MARK_LANE_PX = 22;
/** Between the words and their first lane. */
const MARK_OFFSET_PX = 2;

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
  /** Kept the same array while the spans stay: a new one lays every bar out again. */
  entities: ReadonlyArray<SpannedAnnotationEntity<EditableAnnotationEntity>>;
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
  /** Read-only marks that choose their span (`onSelectAnnotation`), as the list beside the text shows it. */
  linked?: boolean;
  selectedId?: string | null;
  emptyText?: string;
  selectLabel: string;
  addLabel: string;
  deleteLabel: string;
  /** Names the list of the spans under the text, such as "Annotations in petition 1". */
  annotationListLabel: string;
  /**
   * Adds a span for words selected in the text, with the label chosen in a small box under it. Without `editable`,
   * the text stays read-only for its other spans and only takes new ones, such as a reader's comments.
   */
  onAddAnnotation?: (annotation: {
    type: string;
    value: string;
    start: number;
    end: number;
    note: string;
  }) => void;
  /** The labels a new span may take, where they are not `labelOptions`, which also colour the spans already drawn. */
  addLabelOptions?: AnnotationLabelOption[];
  /** Names a note field in the box that adds a span; without it, the box has none. */
  noteLabel?: string;
  onUpdateAnnotationType?: (entityId: string, type: string) => void;
  onDeleteAnnotation?: (entityId: string) => void;
  onSelectAnnotation?: (entityId: string | null) => void;
}

interface PendingSelection {
  start: number;
  end: number;
  value: string;
  type: string;
  note: string;
}


export default function AnnotationTextEditor({
  title,
  text,
  entities,
  evidence,
  framed = true,
  labelOptions = [],
  addLabelOptions = labelOptions,
  noteLabel,
  labelNames,
  editable = false,
  linked = false,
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
  // The spans pointed at or chosen: their words get the highlight behind them, their chips the highlight colour.
  const pointed = new Set([...(tooltip.shown?.content ?? []).map((span) => span.id), ...(selectedId ? [selectedId] : [])]);
  const noteIdPrefix = useId();
  const [pieces, setPieces] = useState<Array<AnnotationSpanLane<EditableAnnotationEntity>>>([]);
  const focusedBar = useRef<HTMLElement | null>(null);
  const textEvidence = useTextEvidence(editable ? undefined : evidence);
  const segments = useMemo(() => buildAnnotationTextSegments(text, entities, textEvidence.boundaries), [entities, textEvidence.boundaries, text]);
  const renderSegments = useMemo(() => splitAnnotationTextSegments(segments), [segments]);
  const nameOf = (type: string) => labelNames?.get(type) ?? type;
  const describe = (annotation: SpannedAnnotationEntity<EditableAnnotationEntity>) => `${nameOf(annotation.type)}: ${annotation.value}`;
  // A listed span with a note or problems has something to say: its tag takes focus (an unlisted one's note is in its tooltip).
  const noteIdOf = (annotation: SpannedAnnotationEntity<EditableAnnotationEntity>) =>
    annotation.unlisted !== true && (annotation.note || (annotation.problems?.length ?? 0) > 0) ? `${noteIdPrefix}-note-${annotation.id}` : undefined;

  const selectedEntity = entities.find((entity) => entity.id === selectedId) || null;
  const adding = pendingSelection !== null;
  const selectableLabelOptions = useMemo(() => {
    const names = new Set<string>();
    const options: AnnotationLabelOption[] = [];

    // add all labels from github-fetched label list
    (adding ? addLabelOptions : labelOptions).forEach((labelOption) => {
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
  }, [adding, labelOptions, addLabelOptions, pendingSelection?.type, selectedEntity?.type]);

  useLayoutEffect(() => {
    const container = containerRef.current;
    if (container === null) return;
    let active = true;
    let width = -1;
    const layout = () => {
      if (!active) return;
      width = container.clientWidth;
      const sources = [...container.querySelectorAll<HTMLElement>("[data-annotation-source]")];
      for (const source of sources) source.style.removeProperty("--line-room");
      container.style.lineHeight = "";
      container.style.marginTop = "";
      container.style.paddingBottom = "";
      const style = getComputedStyle(container);
      // The text's own leading (`leading-8`) where the style reads none, as in a test's document.
      const leading = Number.parseFloat(style.lineHeight) || 32;
      const context = document.createElement("canvas").getContext("2d");
      // The chip's own font (`.app-mark-chip`), as Daniel's viewer sets it.
      if (context) context.font = `600 ${ANNOTATION_LABEL_FONT_PX}px system-ui, sans-serif`;
      const measure = context === null ? null : (text: string) => context.measureText(text).width;
      // Each line takes the room its own lanes need, as in Daniel's viewer (contract of 25 Nov): the first piece of the
      // line carries a zero-width strut as tall as the line and its lanes (`marks.css`), so the text still flows as one
      // paragraph and no word moves sideways. Where a line starts inside a word that wraps, no piece can carry it: then
      // the room is reserved once for the whole text, as its line spacing. Reserving changes only vertical positions:
      // the lanes are measured again after it.
      for (let pass = 0; pass < 2; pass++) {
        const box = container.getBoundingClientRect();
        const measured: Array<Omit<AnnotationSpanLane<EditableAnnotationEntity>, "lane">> = [];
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
          // Each line's mark names its kind whole, as Daniel's viewer does.
          const label = labelNames?.get(annotation.type) ?? annotation.type;
          const chip = chipWidth(label, measure);
          for (const [top, bounds] of lines) {
            // A chip wider than its words stays within the text at its edges.
            const start = (bounds.left + bounds.right - chip) / 2;
            const shift = Math.max(-start, Math.min(0, box.width - start - chip));
            measured.push({ annotation, top, ...bounds, label, chip, shift });
          }
        }
        const packed = assignAnnotationSpanLanes(measured);
        if (pass === 1) {
          const focused = document.activeElement;
          focusedBar.current = focused instanceof HTMLElement && container.contains(focused) && focused.dataset["annotationId"] !== undefined ? focused : null;
          setPieces(packed);
          break;
        }
        if (packed.length === 0) {
          setPieces(packed);
          break;
        }
        const lanesAt = new Map<number, number>();
        for (const piece of packed) lanesAt.set(piece.top, Math.max(lanesAt.get(piece.top) ?? 0, piece.lane + 1));
        const starts = new Map<number, HTMLElement>();
        for (const source of sources) {
          const rect = source.getClientRects()[0];
          if (rect === undefined || rect.width <= 0) continue;
          const top = Math.round(rect.top - box.top);
          if (!starts.has(top)) starts.set(top, source);
        }
        const firsts = [...lanesAt].map(([top, lanes]) => ({ lanes, first: [...starts].find(([start]) => Math.abs(start - top) < 2)?.[1] }));
        if (firsts.every(({ first }) => first !== undefined)) {
          for (const { lanes, first } of firsts) first?.style.setProperty("--line-room", `${String(leading + lanes * MARK_LANE_PX + MARK_OFFSET_PX)}px`);
          continue;
        }
        const reserve = Math.max(...lanesAt.values()) * MARK_LANE_PX + MARK_OFFSET_PX;
        container.style.lineHeight = `${String(leading + reserve)}px`;
        // A line's added room sits half above its words: the first line's half goes, the last line's lanes get theirs.
        container.style.marginTop = `${String(-reserve / 2)}px`;
        container.style.paddingBottom = `${String(reserve / 2)}px`;
      }
    };
    layout();
    const observer = new ResizeObserver(() => { if (container.clientWidth !== width) layout(); });
    observer.observe(container);
    // Fonts still loading move the words once they come; fonts already there move nothing.
    if (document.fonts.status !== "loaded") void document.fonts.ready.then(layout);
    document.fonts.addEventListener("loadingdone", layout);
    return () => { active = false; observer.disconnect(); document.fonts.removeEventListener("loadingdone", layout); };
  }, [entities, labelNames, renderSegments]);

  useLayoutEffect(() => {
    const previous = focusedBar.current;
    focusedBar.current = null;
    if (previous !== null && !previous.isConnected) {
      containerRef.current?.querySelector<HTMLElement>(`[data-annotation-id=${JSON.stringify(previous.dataset["annotationId"])}]`)?.focus();
    }
  }, [pieces]);

  const defaultLabelName = addLabelOptions[0]?.name;
  if (defaultLabelName && pendingSelection && !pendingSelection.type) {
    setPendingSelection({ ...pendingSelection, type: defaultLabelName });
  }

  const selectAnnotation = (
    event: React.MouseEvent,
    annotation: SpannedAnnotationEntity<EditableAnnotationEntity>
  ) => {
    event.stopPropagation();
    if (editable || linked) {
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
    if (onAddAnnotation === undefined || !containerRef.current) {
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
      type: addLabelOptions[0]?.name || "",
      note: "",
    });
    onSelectAnnotation?.(null);
  };

  const continuations = new Map<SpannedAnnotationEntity<EditableAnnotationEntity>, number>();
  // The first and last line each mark's words run over, by their tops (lanes reorder the pieces): a bracket closes only
  // at its words' first and last piece.
  const lineSpans = new Map<SpannedAnnotationEntity<EditableAnnotationEntity>, { readonly first: number; readonly last: number }>();
  for (const { annotation, top } of pieces) {
    const known = lineSpans.get(annotation);
    lineSpans.set(annotation, { first: Math.min(known?.first ?? top, top), last: Math.max(known?.last ?? top, top) });
  }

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
        className={classNames("app-text relative whitespace-pre-wrap break-words text-base leading-8", framed ? "app-card-muted min-h-20 p-4" : "py-1")}
      >
        {segments.length > 0 ? (
          renderSegments.map((segment) => {
            const { className: followedClass, ...followed } = textEvidence.segmentProps(segment.start);
            return (
              <span
                key={`${segment.start}-${segment.end}`}
                data-annotation-source="true"
                {...followed}
                onClick={(event) => { selectMostSpecificAnnotation(event, segment.annotations); }}
                {...(segment.annotations.length > 0 ? tooltip.hoverProps(segment.annotations) : {})}
                className={classNames(
                  followedClass, editable && segment.annotations.length > 0 && "cursor-pointer",
                  segment.annotations.some((annotation) => pointed.has(annotation.id)) && "app-evidence-highlighted",
                )}
              >{segment.text}</span>
            );
          })
        ) : (
          <span className="app-text-muted text-sm">{emptyText}</span>
        )}
        {pieces.map((piece) => {
          const { annotation, lane, label } = piece;
          // How many of its pieces came before, on earlier lines: its key.
          const continuation = continuations.get(annotation) ?? 0;
          continuations.set(annotation, continuation + 1);
          const option = labelOptionIn(labelOptions, annotation.type);
          const mark = annotation.unlisted ? evidence?.marks.find((mark) => mark.start === annotation.start && mark.end === annotation.end && mark.label === annotation.type) : undefined;
          const keys = mark === undefined ? [] : [mark.key];
          const selected = selectedId === annotation.id || (mark !== undefined && evidence?.selected.has(mark.key));
          const highlighted = selected || pointed.has(annotation.id) || (mark !== undefined && evidence?.highlighted.has(mark.key));
          const interactive = editable || linked || mark !== undefined || noteIdOf(annotation) !== undefined;
          // One mark style for the document page, a statement's (a button) and an annotation's alike.
          const content = <><span aria-hidden="true" className="app-mark-line" /><span className="app-mark-chip">{label}</span></>;
          const style = { ...markColorStyle(option), "--chip-shift": `${String(piece.shift ?? 0)}px`, left: piece.left, width: piece.right - piece.left, top: piece.bottom + MARK_OFFSET_PX + lane * MARK_LANE_PX };
          // A chip wider than its words would hide their line, so the line shows above it (`app-mark-short`).
          // A passage read as a whole, such as a clause, is bracketed rather than underlined (document-view.md A5).
          const className = classNames("app-mark z-10 select-none appearance-none", mark?.shape === "bracket" && classNames("app-mark-bracket", (mark.runsFromBefore === true || piece.top > (lineSpans.get(annotation)?.first ?? piece.top)) && "app-mark-bracket-from-before", (mark.runsOn === true || piece.top < (lineSpans.get(annotation)?.last ?? piece.top)) && "app-mark-bracket-goes-on"), piece.chip > piece.right - piece.left && "app-mark-short", interactive && "cursor-pointer", highlighted && "app-mark-highlighted", (annotation.problems?.length ?? 0) > 0 && "app-mark-refused");
          const hover = tooltip.hoverProps([annotation]);
          if (!interactive) return <span key={`${annotation.id}-${continuation}`} data-annotation-id={annotation.id} aria-hidden="true" style={style} className={className} {...hover}>{content}</span>;
          return <button
            key={`${annotation.id}-${continuation}`} type="button"
            data-annotation-id={annotation.id}
            data-annotation-control={editable ? "true" : undefined}
            aria-label={describe(annotation)} aria-describedby={noteIdOf(annotation)}
            aria-pressed={mark !== undefined || linked ? Boolean(selected) : undefined}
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
      ) : pendingSelection ? (
        <AnnotationEditControls
          value={pendingSelection.value}
          type={pendingSelection.type}
          options={selectableLabelOptions}
          nameOf={nameOf}
          selectLabel={selectLabel}
          disabled={selectableLabelOptions.length === 0}
          onChangeType={(type) => { setPendingSelection((previous) => (previous ? { ...previous, type } : previous)); }}
        >
          {noteLabel === undefined ? null : (
            <TextArea
              aria-label={noteLabel} placeholder={noteLabel} rows={1} className={classNames(FORM_COMPACT_CONTROL_CLASS, "min-w-[16rem] flex-1")}
              value={pendingSelection.note}
              onChange={(event) => { const note = event.target.value; setPendingSelection((previous) => (previous ? { ...previous, note } : previous)); }}
            />
          )}
          <AppButton type="button" onClick={handleAddAnnotation} disabled={!pendingSelection.type} variant="primary" size="xs">
            <PlusIcon className="h-4 w-4" />
            {addLabel}
          </AppButton>
        </AnnotationEditControls>
      ) : null}
    </section>
  );
}
