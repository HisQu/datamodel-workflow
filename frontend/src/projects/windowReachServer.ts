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

/** One read the web app sent: what the server answered at that moment, held until the test lets it arrive. */
interface Sent {
  readonly kind: "list" | "overview";
  /** Whether this answer says the person may read the chronicle. */
  readonly open: boolean;
  /** Whether an answer arrives at all: a failed read says nothing. */
  readonly answers: boolean;
  state: "pending" | "arrived" | "dropped";
  readonly arrive: () => void;
}

/**
 * A server double for the chronicle: whether the list holds it and whether its read succeeds, at the moment each
 * read is sent. Every read waits until the test lets it arrive, in any order; an aborted read never arrives.
 */
export class ChronicleServer {
  listed = false;
  workshopListed = true;
  readable = false;
  /** Lists sent now fail on the way back, as when the server can't be reached. */
  unreachable = false;
  /** Reads sent now answer even after they were stopped, as an answer already on its way does. */
  deaf = false;
  readonly sent: Sent[] = [];

  /** Grant or end View: list and read agree, as for any project but the DMW core. */
  set(open: boolean): void {
    this.listed = open;
    this.readable = open;
    this.unreachable = false;
  }

  readonly listProjects = (signal?: AbortSignal): Promise<readonly ProjectSummary[]> => {
    const answer = [...(this.workshopListed ? [WORKSHOP] : []), ...(this.listed ? [CHRONICLE_LISTED] : [])];
    const unreachable = this.unreachable;
    return this.hold(
      "list",
      this.listed,
      signal,
      (resolve, reject) => {
        if (unreachable) reject(new UiErrorException({ kind: "serverUnreachable" }));
        else resolve(answer);
      },
      !unreachable,
    );
  };

  readonly readProject = (projectId: string, signal?: AbortSignal): Promise<ProjectOverview> => {
    const open = projectId !== CHRONICLE.projectId || this.readable;
    const project = projectId === CHRONICLE.projectId ? CHRONICLE : WORKSHOP;
    return this.hold("overview", open, signal, (resolve, reject) => {
      if (open) resolve({ project, decisions: new Map() });
      else reject(lacksView());
    });
  };

  pending(): number[] {
    return this.sent.flatMap((read, index) => (read.state === "pending" ? [index] : []));
  }

  /** Lets read `index` (in the order sent) arrive. */
  async arrive(index: number): Promise<void> {
    this.sent[index]?.arrive();
    await settle();
  }

  /**
   * The rule, from its sentence alone ("the newest answer by order of sending"): among the answers that arrived, the
   * one sent last says whether the chronicle is open; `null` while none arrived.
   */
  newestSays(): "open" | "refused" | null {
    let newest: Sent | null = null;
    for (const read of this.sent) if (read.state === "arrived" && read.answers) newest = read;
    return newest === null ? null : newest.open ? "open" : "refused";
  }

  private hold<T>(
    kind: Sent["kind"],
    open: boolean,
    signal: AbortSignal | undefined,
    answer: (resolve: (value: T) => void, reject: (error: unknown) => void) => void,
    answers = true,
  ): Promise<T> {
    const deaf = this.deaf;
    return new Promise<T>((resolve, reject) => {
      const read: Sent = {
        kind,
        open,
        answers,
        state: "pending",
        arrive: () => {
          if (read.state !== "pending") return;
          read.state = "arrived";
          answer(resolve, reject);
        },
      };
      this.sent.push(read);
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
