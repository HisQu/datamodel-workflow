import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { WorkspaceLink } from "../../../../shell/workspace";
import type { SourceDocument } from "../../../../api/content/sourcesApi";
import { displayKeyOf } from "../../../../api/content/documentSegments";
import { appPaths } from "../../../../shared/routing/appPaths";
import EmptyState from "../../../../ui/feedback/EmptyState";
import {
  createAnnotationLabelOptions,
  getAnnotationLabelOption,
  labelOptionIn,
  type AnnotationLabelOption,
} from "../../../annotation/annotationLabels";
import type { SpannedAnnotationEntity } from "../../../annotation/annotationSpans";
import AnnotationTextEditor, { type EditableAnnotationEntity } from "../../../annotation/AnnotationTextEditor";
import type { EvidenceLayer, EvidenceMark } from "../../../annotation/textEvidence";
import { CHAT_SELECTION_ITEM, type ChatReference } from "../../../chatReferences";
import { documentOffsetsOf, placeAnnotations, placeEvidence, type IndexedAnnotation } from "../../../annotation";
import AnnotationGroups from "../../../annotation/AnnotationGroups";
import UnplacedAnnotations from "../../../annotation/UnplacedAnnotations";
import { useSegmentNamer } from "../useSegmentNamer";
import { pageMapOf, SOURCE_URL_METADATA_KEY } from "../pageMap";
import { classNames } from "../../../../ui/styles/classNames";
import SegmentPages from "../SegmentPages";
import AskAboutSegment from "./AskAboutSegment";

/** An annotation set drawn on the text: its annotations, and the names and colours of their labels. */
export interface DrawnAnnotations {
  readonly annotations: readonly IndexedAnnotation[];
  readonly labelNames: ReadonlyMap<string, string>;
  readonly labelOptions: AnnotationLabelOption[];
}

/**
 * A reader's comments on the text (a reading round's missing items): each drawn on its words with its kind, and words
 * selected in the text open a small box under them that comments on them (the owner, 15 Dec: "these need to be possible
 * to be marked where they belong and each of them pops up also the choice for the rror type").
 */
export interface TextComments {
  /** In code points of the whole document, as annotations are anchored: the kind as `label`, the comment as `note`. */
  readonly comments: readonly IndexedAnnotation[];
  /** The kinds a comment takes, with their names and colours. */
  readonly kinds: Omit<DrawnAnnotations, "annotations">;
  /** The comment shown in the text, by its index; `null` for none. */
  readonly chosen: number | null;
  readonly kindLabel: string;
  readonly noteLabel: string;
  readonly addLabel: string;
  readonly onAdd: (comment: {
    readonly start: number;
    readonly end: number;
    readonly quote: string;
    readonly kind: string;
    readonly note: string;
  }) => void;
}

interface DocumentPartsProps {
  /** Visibility affects the entity overlay only; its label palette and statement evidence stay fixed. */
  readonly showEntityAnnotations?: boolean;
  /** Only the document page opts into local segment navigation; embedded text opens content. */
  readonly segmentLinks?: "local";
  /** Graph source keys carry identity, not a human segment name or a content address. */
  readonly projected?: boolean;
  /** Human part names: from projected source facts, whose keys remain opaque; else, where given, over the segment's own. */
  readonly names?: ReadonlyMap<string, string>;
  /** A projected part's document segment, by its key, where it is one: its name opens it, and work starts there (#104). */
  readonly paths?: ReadonlyMap<string, string>;
  readonly document: Pick<SourceDocument, "ref" | "fullText" | "segments" | "metadata"> & {
    readonly corpusId?: string;
  };
  /** The spans drawn on the text; `null` draws none. */
  readonly annotations: DrawnAnnotations | null;
  /** Evidence on the text, anchored in code points of the whole document; `null` for none. */
  readonly evidence: EvidenceLayer | null;
  /** By display piece key, or source path for a source-level aside on its first piece. */
  readonly asides?: ReadonlyMap<string, ReactNode>;
  /** What each part's head also says, by segment path, such as its date and archive reference. */
  readonly heads?: ReadonlyMap<string, ReactNode>;
  /** The annotation set's spans listed after each part, grouped by label, instead of `asides` (document-view.md §1). */
  readonly annotationsListed?: boolean;
  /** The span chosen there or on its mark, by its ID, as the address keeps it; without `onChooseSpan`, kept here. */
  readonly chosenSpan?: string | null;
  readonly onChooseSpan?: (id: string | null) => void;
  /** Where selecting a part's text asks the agent about it (F96); `undefined` without a project. */
  readonly askInProject: string | undefined;
  /** What such a selection also sends: the annotation set on screen, so the agent reads the labels the reader saw (PC-6). */
  readonly askWith?: Omit<ChatReference, "quote"> | null;
  /** Whether each part's head and text stay at the top while what follows it is read (#261). */
  readonly pinned?: boolean;
  /** A reader's comments, drawn on the text and added from words selected there; without them, it takes none. */
  readonly comments?: TextComments;
}

const NO_ASIDES: ReadonlyMap<string, ReactNode> = new Map();
const NO_LABEL_NAMES: ReadonlyMap<string, string> = new Map();
const NO_PROBLEMS: ReadonlyMap<number, readonly string[]> = new Map();
const NO_MARKS: readonly EvidenceMark[] = [];
const NO_SPANS: readonly SpannedAnnotationEntity<EditableAnnotationEntity>[] = [];
const COMMENT = "comment:";

/**
 * Labelled evidence as the annotations' bars (Johannes, 4 Nov 06:51: "the annotation view is a must with the spans,
 * similar to the regest viewer"; 10:46: "I don'T see the spans"): each labelled piece in a part, under its exact
 * words, with its label at the span; one renderer for every span on the text.
 */
function labelledBars(
  text: string,
  marks: readonly EvidenceMark[],
): SpannedAnnotationEntity<EditableAnnotationEntity>[] {
  return marks.flatMap((mark) =>
    mark.label === undefined || mark.end <= mark.start
      ? []
      : [
          {
            id: `evidence:${mark.key}:${String(mark.start)}`,
            type: mark.label,
            value: text.slice(mark.start, mark.end),
            start: mark.start,
            end: mark.end,
            // The statement lists itself after the text, once (F94).
            unlisted: true,
          },
        ],
  );
}

/** The mark of span `id` in `root`. */
function markIn(root: HTMLElement | null, id: string): HTMLElement | null {
  return root?.querySelector<HTMLElement>(`[data-annotation-id=${JSON.stringify(id)}]`) ?? null;
}

/**
 * A document's text, once, part by part (O-1): each part's name links to the part and names
 * its pages; its text carries the spans of the annotation set on screen and the evidence for
 * what follows it. What a part has follows its text at every width, as Daniel's page has it
 * (Johannes, 25 Nov 02:23: "daniels layout makes most sense"). The Documents page's one view
 * of the text: no second copy of it (F94).
 */
export default function DocumentParts({
  document,
  annotations,
  evidence,
  asides = NO_ASIDES,
  heads = NO_ASIDES,
  askInProject,
  askWith = null,
  segmentLinks,
  projected = false,
  names = NO_LABEL_NAMES,
  paths = NO_LABEL_NAMES,
  showEntityAnnotations = true,
  annotationsListed = false,
  chosenSpan = null,
  onChooseSpan,
  pinned = false,
  comments,
}: DocumentPartsProps) {
  const { t } = useTranslation();
  const segmentDisplayName = useSegmentNamer(document.corpusId);
  const root = useRef<HTMLDivElement>(null);
  // The span chosen in the list after the text or on its mark, by its ID: each side shows the other.
  const [ownChoice, setOwnChoice] = useState<string | null>(null);
  const chosenComment = comments?.chosen ?? null;
  const chosen =
    chosenComment !== null ? `${COMMENT}${String(chosenComment)}` : onChooseSpan === undefined ? ownChoice : chosenSpan;
  const choose = onChooseSpan ?? setOwnChoice;
  useEffect(() => {
    if (chosen !== null) markIn(root.current, chosen)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [chosen]);
  // From the list, the keyboard follows to the mark.
  const reveal = (id: string) => {
    choose(id);
    requestAnimationFrame(() => {
      markIn(root.current, id)?.focus({ preventScroll: true });
    });
  };
  const placement = useMemo(
    () => placeAnnotations(document, showEntityAnnotations ? (annotations?.annotations ?? []) : []),
    [document, annotations, showEntityAnnotations],
  );
  const commentsOn = comments?.comments;
  // A comment is drawn on its words alone: the reader's list of them is beside the text.
  const commentsByPart = useMemo(
    () =>
      new Map(
        placeAnnotations(document, commentsOn ?? []).segments.map(
          (part) =>
            [
              displayKeyOf(part),
              part.annotations.map((span) => ({ ...span, id: `${COMMENT}${span.id}`, unlisted: true })),
            ] as const,
        ),
      ),
    [document, commentsOn],
  );
  const evidenceMarks = evidence?.marks;
  const evidenceByPart = useMemo(() => placeEvidence(document, evidenceMarks ?? []), [document, evidenceMarks]);
  // Each part's spans and labelled bars, kept while the text, the marks and the set stay: pointing at a statement
  // re-renders the parts, and new arrays would lay out every bar again (#260).
  const entitiesByPart = useMemo(
    () =>
      new Map(
        placement.segments.map((part) => {
          const key = displayKeyOf(part);
          // Listed after the text, the spans are not listed again under it.
          const spans = annotationsListed
            ? part.annotations.map((span) => ({ ...span, unlisted: true }))
            : part.annotations;
          return [
            key,
            [
              ...spans,
              ...(commentsByPart.get(key) ?? NO_SPANS),
              ...labelledBars(part.text, evidenceByPart.get(key) ?? NO_MARKS),
            ],
          ] as const;
        }),
      ),
    [placement, commentsByPart, evidenceByPart, annotationsListed],
  );
  const pages = useMemo(() => pageMapOf(document.metadata), [document.metadata]);
  // A labelled statement's bars take the colour of its tone (its kind's class), the same in every language: the tones on
  // the text, ordered by their IRIs, each take a place of their own after the annotation set's labels, as a label list's
  // labels do, so no two kinds look alike (usability round 5: hashed, two kinds were near-identical greens).
  const kinds = comments?.kinds;
  const labelOptions = useMemo(() => {
    const drawn = annotations?.labelOptions ?? [];
    // A colour the view gives the mark's family wins (document-view.md: families of colour are the project's data).
    const labelTones = [
      ...new Map(
        (evidenceMarks ?? []).flatMap((mark) =>
          mark.label === undefined
            ? []
            : [[mark.label, { tone: mark.tone ?? mark.label, colour: mark.colour }] as const],
        ),
      ),
    ];
    const tones = [...new Set(labelTones.map(([, { tone }]) => tone))].sort();
    const toneOptions = new Map(
      createAnnotationLabelOptions([...drawn.map((option) => option.name), ...tones])
        .slice(drawn.length)
        .map((option) => [option.name, option] as const),
    );
    return [
      ...drawn,
      ...labelTones.map(([label, { tone, colour }]) => ({
        ...(toneOptions.get(tone) ?? getAnnotationLabelOption(tone)),
        ...(colour === undefined ? {} : { color: colour }),
        name: label,
      })),
      ...(kinds?.labelOptions ?? []),
    ];
  }, [annotations, evidenceMarks, kinds]);
  const labelNames = useMemo(
    () => new Map([...(kinds?.labelNames ?? []), ...(annotations?.labelNames ?? [])]),
    [annotations, kinds],
  );
  if (document.fullText === "") {
    return <EmptyState className="px-4 py-6 sm:px-0">{t("sources.document.noFullText")}</EmptyState>;
  }
  const nameOfLabel = (type: string) => labelNames.get(type) ?? type;
  return (
    <div ref={root} className="app-divide-y">
      {placement.segments.map((part) => {
        const key = displayKeyOf(part),
          first = part.continuation !== true;
        const name = projected
          ? (names.get(part.segmentPath) ?? null)
          : part.segmentPath === ""
            ? null
            : (names.get(part.segmentPath) ?? segmentDisplayName(part.segmentPath));
        const listed =
          annotationsListed && part.annotations.length > 0 ? (
            <AnnotationGroups
              spans={part.annotations}
              nameOf={nameOfLabel}
              optionOf={(type) => labelOptionIn(labelOptions, type)}
              label={
                name === null
                  ? t("threads.output.annotationsInText")
                  : t("threads.output.annotationsInSegment", { segment: name })
              }
              onReveal={reveal}
              chosen={chosen}
            />
          ) : undefined;
        const aside = annotationsListed
          ? listed
          : (asides.get(key) ?? (first ? asides.get(part.segmentPath) : undefined));
        // The line breaks between parts are no part of their own: drawn, each was an empty band between two rules.
        // So are a container's own whitespace pieces between its children: drawn, each was an empty box with the
        // container's name (walk 12, N23). Its first piece keeps the container's anchor, where its jumps land.
        const container = part.displayKey !== undefined;
        if (
          (name === null || container) &&
          aside === undefined &&
          part.text.trim() === "" &&
          part.annotations.length === 0
        ) {
          return container && first && part.segmentPath !== "" ? (
            <span key={key} id={`segment-${part.segmentPath}`} />
          ) : null;
        }
        const end = part.start + Array.from(part.text).length;
        // The document segment the part is: its own path, or for a projected part the one the graph names.
        const segmentPath = projected ? (paths.get(part.segmentPath) ?? null) : part.segmentPath;
        const head = first ? heads.get(part.segmentPath) : undefined;
        return (
          <section
            key={key}
            id={part.segmentPath === "" || !first ? undefined : `segment-${part.segmentPath}`}
            aria-label={name ?? undefined}
            // A passage selected in the text belongs with the statements beside it (#255).
            {...{ [CHAT_SELECTION_ITEM]: "" }}
            className="py-3"
          >
            {/* Pinned, the part's head and text stay in view while its cards scroll under them (#261, Q1 A). */}
            <div className={classNames("min-w-0", pinned && "app-pinned-text")}>
              {name === null && head === undefined ? null : (
                <p className="flex flex-wrap items-baseline gap-x-3 gap-y-1 pb-1 text-xs">
                  {name === null ? null : segmentPath === null ? (
                    <span className="text-base font-semibold">{name}</span>
                  ) : (
                    <WorkspaceLink
                      route={appPaths.sourceDocument(document.ref, segmentPath)}
                      placement={segmentLinks === "local" ? "active" : "content"}
                      className="app-link text-base font-semibold"
                    >
                      {name}
                    </WorkspaceLink>
                  )}
                  <SegmentPages
                    pages={pages}
                    sourceUrl={document.metadata[SOURCE_URL_METADATA_KEY]}
                    start={part.start}
                    end={end}
                  />
                  {head}
                </p>
              )}
              <AskAboutSegment
                projectId={askInProject}
                version={document.ref}
                segmentPath={segmentPath ?? ""}
                name={name}
                enclosing={askWith}
              >
                <AnnotationTextEditor
                  text={part.text}
                  entities={entitiesByPart.get(key) ?? NO_SPANS}
                  selectedId={chosen}
                  linked={annotationsListed}
                  onSelectAnnotation={choose}
                  evidence={evidence === null ? undefined : { ...evidence, marks: evidenceByPart.get(key) ?? NO_MARKS }}
                  labelNames={labelNames}
                  labelOptions={labelOptions}
                  {...(comments === undefined
                    ? {}
                    : {
                        addLabelOptions: comments.kinds.labelOptions,
                        noteLabel: comments.noteLabel,
                        onAddAnnotation: (added) => {
                          comments.onAdd({
                            ...documentOffsetsOf(part, added),
                            quote: added.value,
                            kind: added.type,
                            note: added.note,
                          });
                        },
                      })}
                  selectLabel={comments?.kindLabel ?? t("threads.output.annotationLabel")}
                  addLabel={comments?.addLabel ?? t("threads.output.annotationAdd")}
                  deleteLabel={t("threads.output.annotationDelete")}
                  annotationListLabel={
                    name === null
                      ? t("threads.output.annotationsInText")
                      : t("threads.output.annotationsInSegment", { segment: name })
                  }
                />
              </AskAboutSegment>
            </div>
            {aside !== undefined ? <div className="mt-2 min-w-0">{aside}</div> : null}
          </section>
        );
      })}
      <UnplacedAnnotations
        annotations={placement.unplaced}
        labelNames={annotations?.labelNames ?? NO_LABEL_NAMES}
        problems={NO_PROBLEMS}
      />
    </div>
  );
}
