import { act } from "react";
import type { ProjectOverview, ProjectSummary } from "../api/projectsApi";
import { UiErrorException } from "../errors/uiError";

/** The fictional project whose name must show only while the window may name it. */
export const CHRONICLE: ProjectSummary = {
  projectId: "0193f1a2-7c00-7000-8000-00000000c0de",
  name: "Fictional chronicle",
  installationOwned: false,
  basis: null,
};
/** The chronicle as the list serves it: with its DMW basis, which only the list carries (F63). */
export const CHRONICLE_LISTED: ProjectSummary = {
  ...CHRONICLE,
  basis: { libraryVersion: "dmw-library@0000000", release: "1.0.0", updateChangeSetId: null },
};
/** A project the person can always open: its name shows throughout. */
export const WORKSHOP: ProjectSummary = {
  projectId: "0193f1a2-7c00-7000-8000-0000000000aa",
  name: "Fictional workshop",
  installationOwned: false,
  basis: null,
};

/** The server's refusal of the chronicle's read for lacking View (accounts.md GS-8): it names no one. */
export const LACKS_VIEW = {
  action: "read_project",
  resource_kind: "project",
  refusal: "missing_permission",
  concern: "viewer",
  remedy: { needs: "view", holders: [], holder_groups: [], deciders: [], can_request: true },
};
const lacksView = () =>
  new UiErrorException({
    kind: "problem",
    problem: {
      type: "",
      title: "",
      status: 403,
      detail: "",
      instance: "",
      code: "permission_denied",
      requestId: "",
      details: LACKS_VIEW,
    },
  });

/** One read the web app sent: judged by the server at one moment, and held until the test lets its answer arrive. */
interface Sent {
  readonly kind: "list" | "overview";
  /** Whether an answer arrives at all: a failed read says nothing. */
  readonly answers: boolean;
  /** What the server found, and its place among the judgements; `null` until it looked. */
  judged: { readonly open: boolean; readonly turn: number } | null;
  state: "pending" | "arrived" | "dropped";
  /** How many reads had been sent when it arrived. */
  arrivedAfter: number;
  readonly judge: () => void;
  readonly arrive: () => void;
}

/**
 * A server double for the chronicle: whether the list holds it and whether its read succeeds, at the moment the server
 * judges each read. Every read waits until the test lets it arrive, in any order; an aborted read never arrives.
 */
export class ChronicleServer {
  listed = false;
  workshopListed = true;
  readable = false;
  /** Lists sent now fail on the way back, as when the server can't be reached. */
  unreachable = false;
  /** Reads sent now answer even after they were stopped, as an answer already on its way does. */
  deaf = false;
  /** Whether reads sent now are judged at once; otherwise when the test calls `judge`, or as they arrive. */
  judgesAtOnce = true;
  readonly sent: Sent[] = [];
  private judgements = 0;

  /** Grant or end View: list and read agree, as for any project but the DMW core. */
  set(open: boolean): void {
    this.listed = open;
    this.readable = open;
    this.unreachable = false;
  }

  readonly listProjects = (signal?: AbortSignal): Promise<readonly ProjectSummary[]> => {
    const unreachable = this.unreachable;
    return this.hold("list", signal, !unreachable, () => {
      const rows = [...(this.workshopListed ? [WORKSHOP] : []), ...(this.listed ? [CHRONICLE_LISTED] : [])];
      return {
        open: this.listed,
        answer: (resolve, reject) => {
          if (unreachable) reject(new UiErrorException({ kind: "serverUnreachable" }));
          else resolve(rows);
        },
      };
    });
  };

  readonly readProject = (projectId: string, signal?: AbortSignal): Promise<ProjectOverview> => {
    const project = projectId === CHRONICLE.projectId ? CHRONICLE : WORKSHOP;
    return this.hold("overview", signal, true, () => {
      const open = projectId !== CHRONICLE.projectId || this.readable;
      return {
        open,
        answer: (resolve, reject) => {
          if (open) resolve({ project, decisions: new Map() });
          else reject(lacksView());
        },
      };
    });
  };

  pending(): number[] {
    return this.sent.flatMap((read, index) => (read.state === "pending" ? [index] : []));
  }

  /** The server judges read `index` (in the order sent) by what holds now. */
  judge(index: number): void {
    this.sent[index]?.judge();
  }

  /** Lets read `index` arrive. */
  async arrive(index: number): Promise<void> {
    this.sent[index]?.arrive();
    await settle();
  }

  /** What the server found last, among the answers that arrived; `null` while none did. */
  judgedLast(): "open" | "refused" | null {
    const last = this.lastJudged();
    return last === null ? null : last.judged?.open === true ? "open" : "refused";
  }

  /** Whether that answer was sent after every refusal had arrived, so the window can tell it is the newest. */
  tellsItIsNewest(): boolean {
    const last = this.sent.findIndex((read) => read === this.lastJudged());
    return this.told().every((read) => read.judged?.open === true || read.arrivedAfter <= last);
  }

  private told(): Sent[] {
    return this.sent.filter(({ state, answers }) => state === "arrived" && answers);
  }

  private lastJudged(): Sent | null {
    return this.told().reduce<Sent | null>(
      (last, read) => ((read.judged?.turn ?? 0) > (last?.judged?.turn ?? 0) ? read : last),
      null,
    );
  }

  private hold<T>(
    kind: Sent["kind"],
    signal: AbortSignal | undefined,
    answers: boolean,
    look: () => { open: boolean; answer: (resolve: (value: T) => void, reject: (error: unknown) => void) => void },
  ): Promise<T> {
    const deaf = this.deaf;
    return new Promise<T>((resolve, reject) => {
      let answer: ReturnType<typeof look>["answer"] | null = null;
      const read: Sent = {
        kind,
        answers,
        judged: null,
        state: "pending",
        arrivedAfter: 0,
        judge: () => {
          if (read.judged !== null) return;
          const found = look();
          answer = found.answer;
          read.judged = { open: found.open, turn: (this.judgements += 1) };
        },
        arrive: () => {
          if (read.state !== "pending") return;
          read.judge();
          read.state = "arrived";
          read.arrivedAfter = this.sent.length;
          answer?.(resolve, reject);
        },
      };
      this.sent.push(read);
      if (this.judgesAtOnce) read.judge();
      signal?.addEventListener("abort", () => {
        if (deaf || read.state !== "pending") return;
        read.state = "dropped";
        reject(new DOMException("The read was aborted.", "AbortError"));
      });
    });
  }
}

/** Lets React and every answer's continuation run. */
export async function settle(): Promise<void> {
  await act(async () => {
    for (let turn = 0; turn < 30; turn += 1) await Promise.resolve();
  });
}
