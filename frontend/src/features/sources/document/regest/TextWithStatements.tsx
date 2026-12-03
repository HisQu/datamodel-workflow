import { memo, useCallback, useMemo, type ComponentProps } from "react";
import type { RegestActions } from "../../../../vendor/regest-view/actions";
import type { MarkedTextProps } from "../../../../vendor/regest-view/host";
import SharedTextWithStatements from "../../../../vendor/regest-view/view/TextWithStatements";
import { isLaidOut, modelCommits } from "../../../../vendor/regest-view/view/regestParts";
import { useReportShown } from "../../../../shared/loading/shownToConfirm";
import { AskInChatButton, CHAT_SELECTION_ITEM, SelectionToChat, useStatementCorrection, type ChatReference } from "../../../chatReferences";
import TermLink from "../../../knowledgeData/abox/TermLink";
import { useAboxViews } from "../../../knowledgeData/abox/aboxViewProfile";
import { useTermCardsByCommit } from "../../../ontology";
import DocumentParts, { type DrawnAnnotations } from "../parts/DocumentParts";
import { useSegmentNamer } from "../useSegmentNamer";
import "./regestHost";

type SharedProps = ComponentProps<typeof SharedTextWithStatements>;

interface TextWithStatementsProps extends Omit<SharedProps, "text" | "cards" | "views" | "actions"> {
  /**
   * The project the statements belong to, whose view at each result's content version lays them
   * out and whose model versions name their terms (AB-5, document-view.md DV-4), whatever the
   * project menu chooses meanwhile (Sol review R3); `null` when it isn't known: then every row
   * shows, its terms by their own names.
   */
  readonly project: string | null;
  /** Where selecting text or a statement asks the agent about it (F96); `undefined` without a project. */
  readonly askInProject: string | undefined;
  /** On the Documents page a part's name opens the part there; embedded text opens content. */
  readonly segmentLinks?: "local";
  /** The annotation set drawn on the text; `null` draws none. */
  readonly annotations: DrawnAnnotations | null;
  /** What a selection in the text also sends, such as the annotation set on screen (PC-6). */
  readonly askWith: Omit<ChatReference, "quote"> | null;
  /** The annotation span the address names (its ID), its mark and its list entry chosen; `onSpan` follows each choice. */
  readonly span?: string | null;
  readonly onSpan?: (id: string | null) => void;
}

/**
 * The shared regest view (`vendor/regest-view`, pinned from Daniel's repository) in DMW: this container reads what it
 * shows (the terms and views of the statements' project), wires what a reader does (a term opens on the Data model,
 * a question goes to the agent, a correction to the agent that wrote the statement) and draws DMW's own marked text,
 * its bars and an annotation set. The view only lays the statements out on it.
 */
function TextWithStatements({ project, askInProject, segmentLinks, annotations, askWith, span = null, onSpan, representation = "statements", ...shared }: TextWithStatementsProps) {
  const commits = useMemo(() => modelCommits(shared.results), [shared.results]);
  const cards = useTermCardsByCommit(project, commits);
  const views = useAboxViews(project, commits);
  // A step that asks to confirm these statements waits until they are laid out.
  useReportShown({ status: isLaidOut(commits, cards, views) ? "loaded" : "loading" });
  const correction = useStatementCorrection();
  const nameSegment = useSegmentNamer();
  const actions = useMemo((): RegestActions => ({
    termLink: (props) => <TermLink {...props} />,
    nameSegment,
    ...(askInProject === undefined ? {} : {
      ask: {
        selectable: (subject, card) => <SelectionToChat projectId={askInProject} subject={subject}>{card}</SelectionToChat>,
        button: (subject) => <AskInChatButton projectId={askInProject} subject={subject} />,
        selectionItem: CHAT_SELECTION_ITEM,
      },
      ...(correction === null ? {} : { correct: correction.correct }),
    }),
  }), [askInProject, correction, nameSegment]);
  const text = useCallback((props: MarkedTextProps) => (
    <DocumentParts
      {...props}
      segmentLinks={segmentLinks}
      annotations={annotations}
      annotationsListed={representation === "annotations"}
      chosenSpan={span}
      onChooseSpan={onSpan}
      askInProject={askInProject}
      askWith={askWith}
    />
  ), [segmentLinks, annotations, representation, span, onSpan, askInProject, askWith]);
  return <SharedTextWithStatements {...shared} cards={cards} views={views} actions={actions} representation={representation} text={text} />;
}

export default memo(TextWithStatements);
