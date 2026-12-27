import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { listenForRefusedRequests } from "../api/http/refusedRequests";
import { listProjects, readProject, type ProjectOverview, type ProjectSummary } from "../api/projectsApi";
import { useSession } from "../session/sessionContext";
import { isAllowed } from "../api/access/decisions";
import { toUiError } from "../errors/uiError";
import { sessionDecision } from "../session/sessionMachine";
import { SharedReads } from "../shared/loading/sharedReads";
import { useLoad, type LoadState } from "../shared/loading/useLoad";
import { readLastProject, rememberLastProject } from "./lastProject";
import { ProjectListContext, type ProjectListValue } from "./projectContext";
import {
  believed,
  flipped,
  isProjectRefusal,
  listAnswer,
  listInDoubt,
  NOTHING_KNOWN,
  openedSinceList,
  overviewInDoubt,
  refusedByList,
  shownProjects,
  withList,
  withOverview,
  type ProjectAnswer,
  type WindowBelief,
} from "./projectBelief";
import { asksForReach, ReachQuestion } from "./reachQuestion";
import { numberRead, readsSent } from "./readOrder";

/** Overviews kept for the window: the open tabs' projects and a few before. */
const OVERVIEWS = 16;

/**
 * The window's one verdict on each project (Q-37; GS-8): a refusal stands from its arrival until a read sent after
 * that says open, whichever read it is (`projectBelief`). It loads the projects the user can see, reads each
 * project's overview once for every scope of it, and keeps the project last worked in: the active tab's, `workedIn`.
 * Only administrators can open the DMW core (F62), and it is never kept: it is read-only, so no new tab starts there
 * (IM-PROJECTS, 24 Nov).
 *
 * The reads that wait, and what happens to an answer when the window has moved on:
 * - The list (on mount, a language change, `reloadProjects`): refuses each project it lacks, and opens each it has
 *   unless a refusal stands; a failed or aborted list says nothing, and a reload forgets nothing.
 * - The list again after a refused answer to any request of the window (`reachQuestion`): the refusal itself changes
 *   no belief. A project the list then lacks is refused as by any list.
 * - The list again after a refusal and an "open" of one project that were on their way together: either may be the
 *   newer, so the refusal stands until that list answers. Not where a list refuses what an overview alone opened: the
 *   project's scopes read it again, below, and that settles it, or the list does if that read says nothing.
 * - A project's overview (a scope's mount, a revision bump, a language change), shared by revision: a refusal counts,
 *   a success unless a refusal stands; a shared or kept answer keeps the number of the read that fetched it.
 * - The belief turned between open and refused: every scope of the project reads it again (a revision bump).
 * - An overview's answer that came too late to count, of the other kind than the belief: its scopes still hold it,
 *   so they read again too; meanwhile a scope's own refusal shows as loading while the belief says open.
 * - The belief turned to refused by an overview's refusal: nothing is read again; its scopes hold that refusal, and
 *   the belief carries it to the others.
 * - An overview opened a project the newest list lacks: the list is read again, once per visit to that project (a
 *   scope opening it), spent when its row lacks the list's; the window's own reads never earn another list.
 * None of them loops: each read again is sent after the answer that caused it, so it is newer; it can be in doubt
 * again only with another read on its way, and those come from the person (a list, a tab opened, a language). A server
 * whose list and overview disagree about one project (the DMW core for anyone but an administrator) costs one overview
 * read per list read, and one more list where the two were on their way together, then is quiet. Whatever a server
 * answers, the window asks for its list at most every 15 seconds.
 */
export default function ProjectProvider({
  workedIn,
  onKept,
  children,
}: {
  workedIn: string | null;
  onKept?: (projectId: string) => void;
  children: ReactNode;
}) {
  const administrator = isAllowed(sessionDecision(useSession().session, "manage_installation"));
  const mayChoose = useCallback(
    (project: ProjectSummary) => !project.installationOwned || administrator,
    [administrator],
  );
  const [revisions, setRevisions] = useState<ReadonlyMap<string, number>>(new Map());
  const [overviews] = useState(() => new SharedReads<ProjectOverview>(OVERVIEWS));
  // Kept in a ref too, so each answer is weighed against the last; reads are numbered as they are sent (`readOrder`).
  const beliefNow = useRef<WindowBelief>(NOTHING_KNOWN);
  const [question] = useState(() => new ReachQuestion());
  const [belief, setBelief] = useState<WindowBelief>(NOTHING_KNOWN);

  const learn = useCallback((change: (current: WindowBelief) => WindowBelief, told: OverviewAnswer | null) => {
    const before = beliefNow.current;
    const after = change(before);
    beliefNow.current = after;
    if (after !== before) setBelief(after);
    // A scope may now hold an answer of the other kind than the belief: the belief turned, or an overview's answer
    // came too late to count. Its project is read again by every scope of it, unless the belief already carries the
    // server's refusal, which every scope can show as it is (the reads that wait, above).
    // An overview can turn only its own project; a list, any.
    const turned = new Set(flipped(before, after, told === null ? undefined : [told.projectId]));
    if (told !== null && believed(after, told.projectId)?.kind !== told.answer.kind) turned.add(told.projectId);
    const reread = [...turned].filter((projectId) => {
      const now = believed(after, projectId);
      return !(now?.kind === "refused" && now.error !== null);
    });
    if (reread.length === 0) return;
    setRevisions((current) => {
      const next = new Map(current);
      for (const projectId of reread) next.set(projectId, (current.get(projectId) ?? 0) + 1);
      return next;
    });
  }, []);

  const loadList = useCallback(
    async (signal: AbortSignal) => {
      const sentAt = numberRead();
      const projects = await listProjects(signal);
      // Stopped while the answer was on its way: nobody waits for it, so it says nothing.
      signal.throwIfAborted();
      const list = listAnswer(sentAt, readsSent(), projects);
      const doubt = listInDoubt(beliefNow.current, list);
      learn((current) => withList(current, list), null);
      question.listAnswered(sentAt);
      if (doubt) question.ask(readsSent());
      return projects;
    },
    [learn, question],
  );
  const { state: listed, reload: reloadProjects, refresh: refreshList } = useLoad(loadList);
  // The question reads the list beside `useLoad`: its failure is nobody's, so it replaces no list a page shows.
  useEffect(() => question.start(loadList), [question, loadList]);
  useEffect(
    () =>
      listenForRefusedRequests((refused) => {
        if (asksForReach(refused)) question.ask(readsSent());
      }),
    [question],
  );

  const readOverview = useCallback(
    (projectId: string, revision: number, signal: AbortSignal) =>
      overviews.read(
        `${projectId}#${String(revision)}`,
        async (read) => {
          const sentAt = numberRead();
          const told = (answer: ProjectAnswer) => {
            const doubt = overviewInDoubt(beliefNow.current, projectId, sentAt, answer.kind);
            learn((current) => withOverview(current, projectId, answer), { projectId, answer });
            if (doubt) question.ask(readsSent());
          };
          try {
            const overview = await readProject(projectId, read);
            told({ kind: "open", sentAt, arrivedAfter: readsSent(), summary: overview.project });
            return overview;
          } catch (caught) {
            const error = toUiError(caught);
            if (isProjectRefusal(error)) told({ kind: "refused", arrivedAfter: readsSent(), error });
            // The read that was to settle a list's refusal failed, or its page closed: the list settles it.
            else if (refusedByList(beliefNow.current, projectId)) question.ask(readsSent());
            throw caught;
          }
        },
        signal,
      ),
    [overviews, learn, question],
  );

  // A project a newer overview opened that the newest list lacks: the list is read again, so its row gets what only
  // the list serves (its basis, F63) and the list's order. Each visit to a project (a scope opening it, a kept
  // overview included) earns one such read for that project, spent when its row lacks the list's; the window's own
  // reads earn none, so lists that keep disagreeing with the reads cannot keep each other going.
  const followUps = useRef(new Set<string>());
  const [visits, setVisits] = useState(0);
  const projectVisited = useCallback((projectId: string) => {
    followUps.current.add(projectId);
    setVisits((count) => count + 1);
  }, []);
  useEffect(() => {
    const due = openedSinceList(belief).filter(({ projectId }) => followUps.current.has(projectId));
    if (due.length === 0) return;
    for (const { projectId } of due) followUps.current.delete(projectId);
    refreshList();
  }, [belief, visits, refreshList]);

  // The list readers get is derived from the belief, never the raw answer: without what was refused since.
  const projects = useMemo<LoadState<readonly ProjectSummary[]>>(
    () => (listed.status === "loaded" ? { status: "loaded", value: shownProjects(belief) ?? [] } : listed),
    [listed, belief],
  );

  // The saved default counts only once the list confirms it (IM-PROJECTS, 24 Nov): one naming DMW's own
  // project or a project gone is dropped, as if none was saved; until the list loads, the workspace has none.
  useEffect(() => {
    if (projects.status !== "loaded") return;
    const saved = readLastProject();
    if (saved !== null && isWorkPlace(projects.value, saved)) onKept?.(saved);
    else if (saved !== null) rememberLastProject(null);
  }, [projects, onKept]);

  const choosable = projects.status === "loaded" && workedIn !== null && isWorkPlace(projects.value, workedIn);
  useEffect(() => {
    if (!choosable) return;
    rememberLastProject(workedIn);
    onKept?.(workedIn);
  }, [choosable, workedIn, onKept]);

  const believedNow = useCallback((projectId: string) => believed(belief, projectId), [belief]);
  const decisionsRevision = useCallback((projectId: string) => revisions.get(projectId) ?? 0, [revisions]);
  const decisionsChanged = useCallback((projectId: string) => {
    setRevisions((current) => new Map(current).set(projectId, (current.get(projectId) ?? 0) + 1));
  }, []);

  const value = useMemo<ProjectListValue>(
    () => ({
      projects,
      believed: believedNow,
      readOverview,
      projectVisited,
      mayChoose,
      reloadProjects,
      decisionsRevision,
      decisionsChanged,
    }),
    [
      projects,
      believedNow,
      readOverview,
      projectVisited,
      mayChoose,
      reloadProjects,
      decisionsRevision,
      decisionsChanged,
    ],
  );
  return <ProjectListContext.Provider value={value}>{children}</ProjectListContext.Provider>;
}

/** An overview's answer about `projectId`. */
interface OverviewAnswer {
  readonly projectId: string;
  readonly answer: ProjectAnswer;
}

/** A project work may open in without asking: listed, and not DMW's own, which is read-only. */
function isWorkPlace(projects: readonly ProjectSummary[], projectId: string): boolean {
  return projects.some((project) => project.projectId === projectId && !project.installationOwned);
}
