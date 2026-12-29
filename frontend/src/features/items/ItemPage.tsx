import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";
import { decodeProcessItemContent } from "../../api/content/authoring/processContentDecoders";
import { itemLifecycle } from "../../api/content/itemLifecycle";
import { getItemVersion } from "../../api/content/itemsApi";
import { getItemViewer } from "../../api/content/typePresentations";
import { isBoardOrIssue } from "../../api/content/workItemsApi";
import { useProjects } from "../../projects/projectContext";
import { useTabTitle } from "../../shell/workspace";
import { useLoad } from "../../shared/loading/useLoad";
import CopyReference from "../../ui/content/CopyReference";
import { DiscussionPanel } from "../discussion";
import ItemLifecycleBadge from "./ItemLifecycleBadge";
import KindOfLine from "./KindOfLine";
import { ItemOriginLine } from "./home/ItemOrigin";
import UpstreamFileLine from "./home/UpstreamFileLine";
import ItemTakeOver from "./ItemTakeOver";
import ItemVersions from "./ItemVersions";
import ProcessItemActions from "./ProcessItemActions";
import Chip from "../../ui/feedback/Chip";
import LoadStatus from "../../ui/feedback/LoadStatus";
import StatusMessage from "../../ui/feedback/StatusMessage";
import { itemKindText } from "../workflows";

import type { ReactNode } from "react";
import type { ItemVersion } from "../../api/content/itemsApi";
import type { ItemViewer } from "../../api/content/typePresentations";
import FindInText from "../../ui/content/FindInText";
import MarkdownRenderer from "../../ui/content/MarkdownRenderer";
import SourceView from "../../ui/content/source/SourceView";
import { ItemDataModel } from "../ontology";
import ArtifactDetails from "./artifact/ArtifactDetails";
import LabelListView from "./labelList/LabelListView";
import QuestionContentView from "./question/QuestionContentView";
import ToolDetails from "./tool/ToolDetails";

/**
 * `/items/<item id>@<version>`: any project item at one exact version (NFR-16), with its
 * comments and issues (FR-VERSION-6). Reviews link here for connected items. Process items
 * offer Edit and Ask the agent; any item whose pins, or the pins to it, are behind the project's versions offers
 * "Take over new versions" (`ItemTakeOver`); every item lists its versions (`ItemVersions`); an artifact also shows
 * who or what made each, what it was made from and what reads it (authoring-ui.md AU-5, AU-7); a tool shows its
 * declaration and its code (`tool/ToolDetails`).
 */
export default function ItemPage() {
  const { t } = useTranslation();
  const { itemReference = "" } = useParams();
  const projectId = useProjects().selectedProjectId;
  // The version and the viewer module B names for it (#287), read together.
  const load = useCallback(
    (signal: AbortSignal) => Promise.all([getItemVersion(itemReference, signal), getItemViewer(itemReference, signal)]),
    [itemReference],
  );
  const { state, reload } = useLoad(load);
  // A Workflow opened as an item is still a Workflow (IM-SHELL: "Workflow: …").
  useTabTitle(
    state.status === "loaded"
      ? { kind: state.value[0].kind === "workflow" ? "workflow" : "other", name: state.value[0].name }
      : null,
  );
  if (state.status !== "loaded")
    return <LoadStatus state={state} loadingLabel={t("common.loading")} loadingClassName="py-10" onRetry={reload} />;
  const [item, viewer] = state.value;
  return (
    <div className="mx-auto max-w-5xl space-y-4 py-4">
      <header className="space-y-2">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="app-title text-xl font-bold">{item.name}</h2>
          <Chip>{itemKindText(item.kind, t)}</Chip>
          {/* A tool keeps its reference in its stored-file fold (P-F). */}
          {item.kind === "tool" ? null : <CopyReference value={item.reference} />}
        </div>
        {projectId === null ? null : <ItemOriginLine projectId={projectId} item={item} />}
        {projectId === null ? null : <UpstreamFileLine projectId={projectId} itemId={item.itemId} />}
        <KindOfLine definition={item.definition} />
        <ItemLifecycleBadge projectId={projectId} lifecycle={itemLifecycle(item.definition)} />
        {projectId === null ? null : (
          // Edit and the take-over offers share one row; each says nothing where it doesn't apply.
          <div className="flex flex-wrap items-center gap-2">
            <ProcessItemActions projectId={projectId} kind={item.kind} name={item.name} reference={item.reference} />
            <ItemTakeOver projectId={projectId} itemId={item.itemId} reference={item.reference} />
          </div>
        )}
      </header>
      {ITEM_VIEWERS[viewer]({ item, projectId })}
      {/* An artifact's own viewer lists them with who or what made each. */}
      {projectId === null || viewer === "artifact_content" ? null : (
        <ItemVersions projectId={projectId} itemId={item.itemId} shown={item.reference} />
      )}
      {projectId !== null ? (
        <DiscussionPanel
          projectId={projectId}
          subject={{ kind: "item", value: item.itemId }}
          opensIssues={!isBoardOrIssue(item.definition)}
          frame={(panel) => (
            <section className="app-card space-y-2 p-3">
              <h3 className="app-title text-base font-semibold">{t("discussion.title")}</h3>
              {panel}
            </section>
          )}
        />
      ) : null}
    </div>
  );
}

interface ViewerProps {
  readonly item: ItemVersion;
  readonly projectId: string | null;
}

/**
 * A text that is only white space (Unicode's White_Space: `\s` and U+0085, which `\s` misses) shows the notice.
 * Characters that are no white space but draw nothing (a zero-width space, a word joiner) are content somebody
 * stored, rendered as is.
 */
const BLANK = /^[\s\u0085]*$/u;

/**
 * One component per viewer module B names (#287): the item page renders the named one and chooses none. A name with no
 * component here fails the type check. A viewer that cannot show its version says why (`CannotShow`).
 */
const ITEM_VIEWERS: Record<ItemViewer, (props: ViewerProps) => ReactNode> = {
  stored_text: StoredText,
  // A prompt or a skill reads as the text it is written in; its stored definition on request.
  markdown: ({ item }) =>
    item.markdown === null || BLANK.test(item.markdown) ? (
      <CannotShow why="noMarkdown" item={item} />
    ) : (
      <>
        <FindInText key={item.reference}>
          <MarkdownRenderer content={item.markdown} className="app-markdown app-card p-4 text-sm" />
        </FindInText>
        <Fold of="definition" item={item} />
      </>
    ),
  // A tool reads as the script it is (IM-WORKFLOW-LISTS), never as its stored JSON.
  tool_script: ({ item }) => <ToolDetails item={item} />,
  artifact_content: ({ item, projectId }) =>
    projectId === null ? (
      <CannotShow why="noProject" item={item} />
    ) : (
      <>
        <ArtifactDetails projectId={projectId} itemId={item.itemId} reference={item.reference} />
        <Fold of="storedFile" item={item} />
      </>
    ),
  data_model: ({ item }) => <ItemDataModel item={item} />,
  question: ({ item, projectId }) =>
    item.question == null ? (
      <CannotShow why="noMarkdown" item={item} />
    ) : (
      <>
        <section className="app-card p-4">
          <QuestionContentView
            before={null}
            after={item.question}
            projectId={projectId}
            commits={{ before: null, after: null }}
          />
        </section>
        <Fold of="storedFile" item={item} />
      </>
    ),
  label_list: ({ item }) => {
    const content = decodeProcessItemContent(item.kind, item.definition);
    return content?.kind !== "label_list" ? (
      <CannotShow why="noMarkdown" item={item} />
    ) : (
      <>
        <LabelListView
          list={content.definition}
          description={item.description ?? content.definition.description}
          texts={item.labelTexts ?? null}
        />
        <Fold of="storedFile" item={item} />
      </>
    );
  },
};

function StoredText({ item }: ViewerProps) {
  return (
    <SourceView
      label={item.name}
      language={item.textIsTurtle ? "turtle" : "json"}
      value={item.text}
      presentation="full"
    />
  );
}

/** A viewer module B names that cannot show this version says why in its own frame; the stored file stays one click
 * away. */
const CANNOT_SHOW = {
  noMarkdown: "authoring.item.cannotShow.noMarkdown",
  noProject: "authoring.item.cannotShow.noProject",
} as const;

function CannotShow({ why, item }: { readonly why: keyof typeof CANNOT_SHOW; readonly item: ItemVersion }) {
  const { t } = useTranslation();
  return (
    <>
      <StatusMessage tone="warning">{t(CANNOT_SHOW[why])}</StatusMessage>
      <Fold of="storedFile" item={item} />
    </>
  );
}

/** The stored file on request: a closed disclosure still mounts its content, the editor loads only when opened. */
const FOLD_TITLES = {
  definition: "workflows.view.definition",
  storedFile: "authoring.artifactPage.storedFile",
} as const;

function Fold({ of, item }: { readonly of: keyof typeof FOLD_TITLES; readonly item: ItemVersion }) {
  const { t } = useTranslation();
  return (
    <details className="app-card p-3">
      <summary className="app-title cursor-pointer text-sm font-semibold">{t(FOLD_TITLES[of])}</summary>
      <SourceView label={item.name} language="json" value={item.text} className="mt-2" />
    </details>
  );
}
