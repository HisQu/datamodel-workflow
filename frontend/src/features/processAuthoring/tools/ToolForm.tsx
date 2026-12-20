import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { readItemFile } from "../../../api/content/itemsApi";
import {
  readStarterToolFile,
  readToolFile,
  type ToolContent,
  type ToolFileReading,
} from "../../../api/content/authoring/toolFilesApi";
import { loadAfterTypingPause, type PausedLoadState } from "../../../shared/loading/afterTypingPause";
import { useLoad, type LoadState } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import SourceView from "../../../ui/content/source/SourceView";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Section from "../../../ui/forms/Section";
import type { CommitBuilder } from "../../changeSets";
import { toolLanguage } from "../../items";
import { askFromForm, useHerePath, useThreadPreparation } from "../../threads";
import AddToChangeSet from "../draft/AddToChangeSet";
import { CheckSummary } from "../draft/DefinitionPanel";
import { changeSetName, saveWording } from "../draft/saveWording";
import { useCopyDestination } from "../draft/useCopyDestination";
import { useProjectName } from "../../../projects/projectContext";
import type { DraftSaveHandle } from "../draft/draftGuardContext";
import { itemEditAt, replacingTargetOf, type ItemTarget } from "../draft/itemEdits";
import { useDefinitionCheck } from "../draft/useDefinitionCheck";
import { useUnsavedDraft } from "../draft/useUnsavedDraft";

export interface ToolBase {
  readonly reference: string;
  readonly itemId: string;
}

/**
 * A tool written by hand (processes.md P-2; IM-WORKFLOW-LISTS "A tool is a script one can
 * read and edit as code"): its file, header and code, in the shared code view, as the tool's
 * page shows it. Module B reads the text into the tool, the server checks it as every draft,
 * and it goes into a change set: code another person runs is reviewed before it runs
 * (four eyes, ADR-0028's executable row). A new tool starts from module B's starter file.
 */
export default function ToolForm({ projectId, base }: { projectId: string; base: ToolBase | null }) {
  const { t } = useTranslation();
  const [target] = useState<ItemTarget>(() => replacingTargetOf(base));
  // Keyed on the reference, not on `base`: a refresh of the same item keeps the draft (Sol R1 S5).
  const reference = base?.reference ?? null;
  const load = useCallback(
    (signal: AbortSignal) =>
      reference === null ? readStarterToolFile(projectId, target.itemId, signal) : readItemFile(reference, signal),
    [projectId, reference, target],
  );
  const { state, reload } = useLoad(load);
  if (state.status !== "loaded")
    return <LoadStatus state={state} loadingLabel={t("authoring.toolPage.loading")} onRetry={reload} />;
  return <ToolFileEditor projectId={projectId} base={base} target={target} initial={state.value} />;
}

interface ToolFileEditorProps {
  readonly projectId: string;
  readonly base: ToolBase | null;
  readonly target: ItemTarget;
  readonly initial: string;
}

function ToolFileEditor({ projectId, base, target, initial }: ToolFileEditorProps) {
  const { t } = useTranslation();
  const [text, setText] = useState(initial);
  const reading = useToolFileReading(projectId, text);
  const { connectSaver, markSaved } = useUnsavedDraft(text);
  const preparation = useThreadPreparation();
  const here = useHerePath();
  const copyIn = useCopyDestination(projectId, base?.reference ?? null);
  const tool = reading.status === "loaded" && reading.value.kind === "tool" ? reading.value.content : null;
  const problems = reading.status === "loaded" && reading.value.kind === "problems" ? reading.value.problems : null;
  // The save stays while the text is read again, so the change set chosen stays too (Sol R1 S1); it saves only the current text's tool.
  const [lastTool, setLastTool] = useState<ToolContent | null>(null);
  if (tool !== null && tool !== lastTool) setLastTool(tool);
  const name = tool?.name ?? lastTool?.name ?? "";
  // A new tool's starter name is the file's placeholder, never a title (E3 visual review): the first one read.
  const [starterName, setStarterName] = useState<string | null>(null);
  if (base === null && starterName === null && tool !== null) setStarterName(tool.name);
  return (
    // One column: code needs the width, in a Run's preparation as on its own page; the checks and the save follow it.
    <div className="space-y-4">
      <div className="flex justify-end">
        {/* The file as written, read or not: an unreadable one is still what the person asks about. */}
        <AppButton
          variant="ghost"
          size="sm"
          onClick={() => {
            preparation.prepare(
              askFromForm(projectId, here, "tool", name, base?.reference ?? null, tool ?? text, copyIn),
            );
          }}
        >
          {t("authoring.tool.withAgent")}
        </AppButton>
      </div>
      <Section title={t("authoring.tool.file")}>
        <p className="app-help-text text-xs">{t("authoring.tool.fileHint")}</p>
        <SourceView
          label={t("authoring.tool.file")}
          language={toolLanguage(tool?.runtime ?? (text.startsWith("//") ? "node" : "python"))}
          value={text}
          presentation="full"
          onChange={setText}
          error={problems === null ? undefined : t("authoring.tool.notATool", { problems: problems.join(" ") })}
        />
      </Section>
      {reading.status === "failed" ? <LoadStatus state={reading} loadingLabel={t("authoring.check.checking")} /> : null}
      {lastTool === null ? (
        <p className="app-help-text text-xs" aria-live="polite">
          {reading.status === "loading" ? t("authoring.check.checking") : t("authoring.tool.blocked")}
        </p>
      ) : (
        <div className="grid items-start gap-4 md:grid-cols-2">
          <ToolSave
            projectId={projectId}
            copyIn={copyIn}
            base={base}
            target={target}
            tool={lastTool}
            starterName={starterName}
            blockedBy={
              tool !== null
                ? null
                : reading.status === "loading"
                  ? t("authoring.check.checking")
                  : t("authoring.tool.blocked")
            }
            connectSaver={connectSaver}
            onSaved={markSaved}
          />
        </div>
      )}
    </div>
  );
}

interface ToolSaveProps {
  readonly projectId: string;
  /** Where the save makes a copy, as the editor shows it (`useCopyDestination`). */
  readonly copyIn: string | null;
  readonly base: ToolBase | null;
  readonly target: ItemTarget;
  readonly tool: ToolContent;
  /** A new tool's starter name, which its title leaves out; `null` for an existing tool. */
  readonly starterName: string | null;
  /** Why the current text can't be saved yet; the tool shown is the last one it read into. */
  readonly blockedBy: string | null;
  readonly connectSaver: (handle: DraftSaveHandle | null) => void;
  readonly onSaved: () => void;
}

/** The server's checks of the tool the file holds, and its save into a change set. */
function ToolSave({
  projectId,
  copyIn,
  base,
  target,
  tool,
  starterName,
  blockedBy,
  connectSaver,
  onSaved,
}: ToolSaveProps) {
  const { t } = useTranslation();
  const project = useProjectName(projectId);
  const check = useDefinitionCheck(projectId, tool, base === null ? null : target.itemId);
  const commits = useCallback(
    (): readonly CommitBuilder[] => [async (head) => [await itemEditAt(projectId, head, target, tool)]],
    [projectId, target, tool],
  );
  return (
    <>
      {/* The verdict is the last tool's: hidden while the current text isn't one (Sol R2-5). */}
      {blockedBy === null ? <CheckSummary check={check} /> : null}
      <AddToChangeSet
        ref={connectSaver}
        projectId={projectId}
        defaultTitle={
          copyIn !== null
            ? t("authoring.tool.copyTitle", { name: changeSetName(t, tool.name), project: copyIn })
            : base !== null
              ? t("authoring.tool.editTitle", { name: changeSetName(t, tool.name) })
              : project === undefined
                ? t("authoring.tool.addTitle", { name: changeSetName(t, tool.name) })
                : tool.name === starterName
                  ? t("authoring.tool.newInTitle", { project })
                  : t("authoring.tool.newNamedInTitle", { project, name: changeSetName(t, tool.name) })
        }
        {...saveWording(t, copyIn !== null ? "copy" : base === null ? "new" : "change", copyIn ?? project)}
        commits={commits}
        blockedBy={blockedBy}
        onSaved={onSaved}
        notice={<p className="app-help-text text-xs">{t("authoring.tool.reviewNotice")}</p>}
      />
    </>
  );
}

/** Module B's reading of the file as it stands, once typing pauses; a reading of an older text is never shown. */
function useToolFileReading(projectId: string, text: string): LoadState<ToolFileReading> {
  const [result, setResult] = useState<{
    readonly text: string;
    readonly state: PausedLoadState<ToolFileReading>;
  } | null>(null);
  useEffect(
    () =>
      loadAfterTypingPause(
        (signal) => readToolFile(projectId, text, signal),
        (state) => {
          setResult({ text, state });
        },
      ),
    [projectId, text],
  );
  return result?.text === text ? result.state : { status: "loading" };
}
