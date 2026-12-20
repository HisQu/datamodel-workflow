import { memo, useCallback, useMemo, useState, type ComponentProps } from "react";
import { useLocation } from "react-router";
import {
  isLaidOut,
  modelCommits,
  TextWithStatements as SharedTextWithStatements,
  type MarkedTextProps,
  type RegestActions,
} from "../../../../vendor/regest-view";
import { useReportShown } from "../../../../shared/loading/shownToConfirm";
import { useWorkspace } from "../../../../shell/workspace";
import BackControl from "../../../../ui/navigation/BackControl";
import { jumpTo } from "../../../../ui/navigation/jumpTarget";
import {
  AskInChatButton,
  CHAT_SELECTION_ITEM,
  SelectionToChat,
  useStatementCorrection,
  type ChatReference,
} from "../../../chatReferences";
import TermLink from "../../../knowledgeData/abox/TermLink";
import { useAboxViews } from "../../../knowledgeData/abox/aboxViewProfile";
import DocumentParts, { type DrawnAnnotations, type TextComments } from "../parts/DocumentParts";
import { useSegmentNamer } from "../useSegmentNamer";

type SharedProps = ComponentProps<typeof SharedTextWithStatements>;

interface TextWithStatementsProps extends Omit<SharedProps, "text" | "views" | "actions"> {
  /**
   * The project the statements belong to, whose view at each result's content version lays them
   * out (AB-5, document-view.md DV-4), whatever the project menu chooses meanwhile (Sol review R3);
   * `null` when it isn't known: then every row shows.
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
  /** A reader's comments, drawn on the text and added from words marked there (a reading round). */
  readonly comments?: TextComments;
}

/**
 * The shared regest view (`vendor/regest-view`, pinned from Daniel's repository) in DMW: this container reads the
 * views of the statements' project (their terms come served with them), wires what a reader does (a term opens on the Data model,
 * a question goes to the agent, a correction to the agent that wrote the statement) and draws DMW's own marked text,
 * its bars and an annotation set. The view only lays the statements out on it.
 */
function TextWithStatements({
  project,
  askInProject,
  segmentLinks,
  annotations,
  askWith,
  span = null,
  onSpan,
  comments,
  representation = "statements",
  controls = null,
  target = null,
  onTarget,
  ...shared
}: TextWithStatementsProps) {
  const commits = useMemo(() => modelCommits(shared.regest.results), [shared.regest.results]);
  const views = useAboxViews(project, commits);
  // A step that asks to confirm these statements waits until they are laid out.
  useReportShown({ status: isLaidOut(commits, views) ? "loaded" : "loading" });
  const correction = useStatementCorrection();
  const nameSegment = useSegmentNamer();
  const actions = useMemo(
    (): RegestActions => ({
      termLink: (props) => <TermLink {...props} />,
      nameSegment,
      // A jump lands as the app's jumps do (F164).
      land: (target, block, takeFocus) => {
        jumpTo(target, block, { takeFocus });
      },
      ...(askInProject === undefined
        ? {}
        : {
            ask: {
              selectable: (subject, card) => (
                <SelectionToChat projectId={askInProject} subject={subject}>
                  {card}
                </SelectionToChat>
              ),
              button: (subject) => <AskInChatButton projectId={askInProject} subject={subject} />,
              selectionItem: CHAT_SELECTION_ITEM,
            },
            ...(correction === null ? {} : { correct: correction.correct }),
          }),
    }),
    [askInProject, correction, nameSegment],
  );
  const text = useCallback(
    (props: MarkedTextProps) => (
      <DocumentParts
        {...props}
        segmentLinks={segmentLinks}
        annotations={annotations}
        annotationsListed={representation === "annotations"}
        chosenSpan={span}
        onChooseSpan={onSpan}
        askInProject={askInProject}
        askWith={askWith}
        comments={comments}
      />
    ),
    [segmentLinks, annotations, representation, span, onSpan, askInProject, askWith, comments],
  );
  // A jump the reader makes is a step in the address, so the workspace's Back and Alt+← return from it (#266, Q3: A);
  // "Zurück" takes that step too, first in the control row, which stays in view while the reader reads on.
  const [jumpedTo, setJumpedTo] = useState<ReadonlySet<string>>(new Set());
  const follow = useCallback(
    (key: string | null, jump: boolean) => {
      if (jump && key !== null) setJumpedTo((keys) => new Set(keys).add(key));
      onTarget?.(key, jump);
    },
    [onTarget],
  );
  const workspace = useWorkspace();
  const { pathname } = useLocation();
  const back =
    target !== null && jumpedTo.has(target) ? (
      <>
        <BackControl
          onBack={() => {
            workspace.back(pathname);
          }}
        />
        {controls}
      </>
    ) : (
      controls
    );
  return (
    <SharedTextWithStatements
      {...shared}
      target={target}
      onTarget={onTarget === undefined ? undefined : follow}
      views={views}
      actions={actions}
      representation={representation}
      text={text}
      controls={back}
    />
  );
}

export default memo(TextWithStatements);
