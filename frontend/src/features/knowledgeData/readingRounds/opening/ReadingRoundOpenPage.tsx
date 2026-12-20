import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useSearchParams } from "react-router";
import { listProjectPeople } from "../../../../api/access/accessApi";
import type { AccessPerson } from "../../../../api/access/accessModel";
import { listProjectItems, type ListedProjectItem } from "../../../../api/content/authoring/processAuthoringApi";
import { listOntologyTerms } from "../../../../api/content/ontologyApi";
import { itemIdOf } from "../../../../api/content/processDefinitions";
import { isAbortError } from "../../../../api/http/httpClient";
import { listDocumentResults, listRunResults } from "../../../../api/knowledgeData/knowledgeDataApi";
import { listReadingRounds, openReadingRound, type ReadingRound } from "../../../../api/knowledgeData/readingRoundsApi";
import ErrorNotice from "../../../../errors/ErrorNotice";
import { reportUiError, toUiError } from "../../../../errors/uiError";
import { useProjects } from "../../../../projects/projectContext";
import ProjectNeeded from "../../../../projects/ProjectNeeded";
import { useSignedInUserId } from "../../../../session/sessionContext";
import { useLoad } from "../../../../shared/loading/useLoad";
import { appPaths } from "../../../../shared/routing/appPaths";
import { useSubmission } from "../../../../shared/state/useSubmission";
import { useTabTitle, WorkspaceLink } from "../../../../shell/workspace";
import AppButton from "../../../../ui/buttons/AppButton";
import LoadStatus from "../../../../ui/feedback/LoadStatus";
import Field from "../../../../ui/forms/Field";
import FieldGroup from "../../../../ui/forms/FieldGroup";
import OptionLabel from "../../../../ui/forms/OptionLabel";
import Section from "../../../../ui/forms/Section";
import { FORM_CONTROL_CLASS } from "../../../../ui/styles/formStyles";
import { useLabelListNames } from "../../../annotation";
import { termCardsOf, type TermCards } from "../../../ontology";
import { useProjectThreads } from "../../../threads";
import DocumentsChoice from "./DocumentsChoice";
import ListKinds from "./ListKinds";
import {
  fromRuns,
  lastRoundChoices,
  openingBlocks,
  roundOpening,
  type OpeningBlock,
  type TickedDocument,
} from "./roundOpening";

/**
 * "Open a reading round" (the owner, 15 Dec: "i asked for a functional user interface"): a title, the
 * documents and the result each is read by, the readers, the two lists, blind until closed; one button
 * opens the round and lands on its page. A detour page, as the other create forms of this size are.
 */
export default function ReadingRoundOpenPage() {
  const { t } = useTranslation();
  useTabTitle({ kind: "other", name: t("data.readingRounds.opening.title") });
  return <OpeningFrame projectId={useProjects().selectedProjectId} />;
}

function OpeningFrame({ projectId }: { projectId: string | null }) {
  const { t } = useTranslation();
  return (
    <div className="mx-auto max-w-3xl space-y-4 py-4">
      <header className="space-y-1">
        <h2 className="app-title text-xl font-bold">{t("data.readingRounds.opening.title")}</h2>
        <p className="app-text-muted text-sm">{t("data.readingRounds.opening.intro")}</p>
      </header>
      {projectId === null ? <ProjectNeeded /> : <LoadedForm key={projectId} projectId={projectId} />}
    </div>
  );
}

function LoadedForm({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  // Opened from the Runs list (`appPaths.newReadingRound(runs)`): the ticked Runs' documents come ticked.
  const [searchParams] = useSearchParams();
  const [runs] = useState(() => (searchParams.get("runs") ?? "").split(",").filter((run) => run !== ""));
  const load = useCallback(
    async (signal: AbortSignal) => {
      const [listing, people, items, ran, terms] = await Promise.all([
        listReadingRounds(projectId, signal),
        listProjectPeople(projectId, signal),
        listProjectItems(projectId, null, signal),
        runs.length === 0 ? null : listRunResults(projectId, runs, signal),
        // The data model's terms at its latest version, to name what the lists' classes attach to; their own names stand in without.
        listOntologyTerms(projectId, null, null, signal).then(termCardsOf, (caught: unknown) => {
          if (isAbortError(caught)) throw caught;
          return null;
        }),
      ]);
      return {
        rounds: listing.rounds,
        statementClass: listing.statementClass,
        terms,
        people,
        labelLists: items.items.filter((item) => item.kind === "label_list"),
        runs,
        brought: ran === null ? null : fromRuns(runs, ran),
      };
    },
    [projectId, runs],
  );
  const { state, reload } = useLoad(load);
  if (state.status !== "loaded")
    return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  return <OpeningForm projectId={projectId} {...state.value} />;
}

interface OpeningFormProps {
  readonly projectId: string;
  readonly rounds: readonly ReadingRound[];
  readonly people: readonly AccessPerson[];
  readonly labelLists: readonly ListedProjectItem[];
  readonly statementClass: string;
  readonly terms: TermCards | null;
  readonly runs: readonly string[];
  /** What the Runs the form was opened from brought; `null` when it was opened from the Documents page. */
  readonly brought: ReturnType<typeof fromRuns> | null;
}

function OpeningForm({
  projectId,
  rounds,
  statementClass,
  terms,
  people,
  labelLists,
  runs,
  brought,
}: OpeningFormProps) {
  const { t } = useTranslation();
  const me = useSignedInUserId() ?? "";
  const navigate = useNavigate();
  // The newest round the person leads gives the lists and the comment rule, in the lists' current versions.
  const [last] = useState(() => lastRoundChoices(rounds, me));
  const current = (item: string | undefined) => labelLists.find((list) => list.itemId === item)?.reference ?? null;
  const [title, setTitle] = useState("");
  const [documents, setDocuments] = useState<ReadonlyMap<string, TickedDocument>>(
    () => brought?.documents ?? new Map(),
  );
  const [readers, setReaders] = useState<ReadonlySet<string>>(new Set());
  const [errorTypes, setErrorTypes] = useState(() => current(last?.errorItem));
  const [slotTypes, setSlotTypes] = useState(() => current(last?.slotItem));
  const [commentRequiredFor, setCommentRequiredFor] = useState<ReadonlySet<string>>(
    () => last?.commentRequiredFor ?? new Set(),
  );
  const [blind, setBlind] = useState(true);
  const errorList = useLabelListNames(errorTypes);
  const slotList = useLabelListNames(slotTypes);
  const submission = useSubmission();

  // Each ticked document's results, read once when it is ticked, newest first.
  const reading = useRef(new Set<string>());
  useEffect(() => {
    for (const [documentId, document] of documents) {
      if (document.results !== null || reading.current.has(documentId)) continue;
      reading.current.add(documentId);
      listDocumentResults(projectId, documentId)
        .catch((caught: unknown) => {
          reportUiError(toUiError(caught));
          return [];
        })
        .then(
          (results) => {
            reading.current.delete(documentId);
            setDocuments((now) => {
              const ticked = now.get(documentId);
              return ticked === undefined ? now : new Map(now).set(documentId, { ...ticked, results });
            });
          },
          () => undefined,
        );
    }
  }, [documents, projectId]);

  const choices = { title, documents, readers, errorTypes, slotTypes, commentRequiredFor, blind };
  const blocks = openingBlocks(choices);
  const said = (...shown: OpeningBlock[]) =>
    blocks
      .filter((block) => shown.includes(block))
      .map((block) => (
        <p key={block} className="app-text-muted text-xs" role="status">
          {t(`data.readingRounds.opening.blocks.${block}`)}
        </p>
      ));
  const toggle = <T,>(set: ReadonlySet<T>, value: T, on: boolean) => {
    const next = new Set(set);
    if (on) next.add(value);
    else next.delete(value);
    return next;
  };
  const listChoice = (label: string, value: string | null, onPick: (reference: string) => void) => (
    <Field label={label}>
      {(control) => (
        <select
          {...control}
          className={FORM_CONTROL_CLASS}
          value={value ?? ""}
          onChange={(event) => {
            onPick(event.target.value);
          }}
        >
          <option value="" disabled>
            {t("data.readingRounds.opening.chooseList")}
          </option>
          {labelLists.map((list) => (
            <option key={list.itemId} value={list.reference}>
              {list.name}
            </option>
          ))}
        </select>
      )}
    </Field>
  );
  return (
    <div className="space-y-4">
      <Section title={t("data.readingRounds.opening.name")}>
        <Field label={t("data.readingRounds.opening.name")} labelHidden>
          {(control) => (
            <input
              {...control}
              className={FORM_CONTROL_CLASS}
              value={title}
              onChange={(event) => {
                setTitle(event.target.value);
              }}
            />
          )}
        </Field>
        {said("title")}
      </Section>
      <Section title={t("data.readingRounds.documents")} hint={t("data.readingRounds.opening.documentsHint")}>
        {brought === null ? null : <RunsBrought projectId={projectId} runs={runs} without={brought.without} />}
        <DocumentsChoice projectId={projectId} ticked={documents} onChange={setDocuments} />
        {said("documents", "loading", "unread")}
      </Section>
      <Section title={t("data.readingRounds.opening.readers")} hint={t("data.readingRounds.opening.readersHint")}>
        <FieldGroup legend={t("data.readingRounds.opening.readers")} legendHidden>
          {people
            .filter((person) => person.active)
            .map((person) => (
              <OptionLabel key={person.userId}>
                <input
                  type="checkbox"
                  checked={readers.has(person.userId)}
                  onChange={(event) => {
                    setReaders(toggle(readers, person.userId, event.target.checked));
                  }}
                />
                <span>{person.displayName}</span>
              </OptionLabel>
            ))}
        </FieldGroup>
        <WorkspaceLink route={appPaths.projectSettingsAccess()} className="app-link text-xs">
          {t("data.readingRounds.opening.addMembers")}
        </WorkspaceLink>
      </Section>
      <Section title={t("data.readingRounds.opening.lists")} hint={t("data.readingRounds.opening.listsHint")}>
        {listChoice(t("data.readingRounds.opening.errorList"), errorTypes, (reference) => {
          setErrorTypes(reference);
          if (itemIdOf(reference) !== last?.errorItem) setCommentRequiredFor(new Set());
        })}
        {said("errorTypes")}
        {errorTypes === null ? null : (
          <ListKinds list={errorTypes} names={errorList} cards={terms} statementClass={statementClass} />
        )}
        {errorList === null || errorList.labels.size === 0 ? null : (
          <FieldGroup legend={t("data.readingRounds.opening.commentFor")} className="grid gap-x-4 sm:grid-cols-2">
            {[...errorList.labels].map(([key, name]) => (
              <OptionLabel key={key}>
                <input
                  type="checkbox"
                  checked={commentRequiredFor.has(key)}
                  onChange={(event) => {
                    setCommentRequiredFor(toggle(commentRequiredFor, key, event.target.checked));
                  }}
                />
                <span>{name}</span>
              </OptionLabel>
            ))}
          </FieldGroup>
        )}
        {listChoice(t("data.readingRounds.opening.slotList"), slotTypes, setSlotTypes)}
        {said("slotTypes")}
        {slotTypes === null ? null : (
          <ListKinds list={slotTypes} names={slotList} cards={terms} statementClass={statementClass} />
        )}
      </Section>
      <OptionLabel align="start">
        <input
          type="checkbox"
          checked={blind}
          onChange={(event) => {
            setBlind(event.target.checked);
          }}
        />
        <span>{t("data.readingRounds.opening.blind")}</span>
      </OptionLabel>
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} compact={true} /> : null}
      <AppButton
        variant="primary"
        disabled={blocks.length > 0 || submission.state.status === "submitting"}
        onClick={() => {
          submission.submit(async () => {
            const opened = await openReadingRound(projectId, roundOpening(choices));
            void navigate(appPaths.readingRound(opened.roundId), { replace: true });
          });
        }}
      >
        {t("data.readingRounds.opening.open")}
      </AppButton>
    </div>
  );
}

/** How many of the Runs the round was opened from brought a result, and which brought none, by title. */
function RunsBrought({
  projectId,
  runs,
  without,
}: {
  projectId: string;
  runs: readonly string[];
  without: readonly string[];
}) {
  const { t } = useTranslation();
  const { state } = useProjectThreads(projectId);
  const titles = new Map(state.status === "loaded" ? state.value.map((run) => [run.threadId, run.title] as const) : []);
  const none = without.map((run) => titles.get(run) ?? t("data.readingRounds.opening.unnamedRun")).join(", ");
  return (
    <p className="text-sm" role="status">
      {t("data.readingRounds.opening.fromRuns", { count: runs.length, have: runs.length - without.length })}
      {without.length === 0 ? null : (
        <> {t("data.readingRounds.opening.runsWithout", { count: without.length, titles: none })}</>
      )}
    </p>
  );
}
