/**
 * Whether this tab runs an older build of the app than the one served now (F89). Each build
 * carries its own id and writes it into `build.json` beside `index.html` (vite.config.ts);
 * that file is never cached (nginx.conf). A tab left open across an update reads a newer id
 * there, and the app offers a reload instead of failing on answers it can no longer read.
 *
 * In development Vite serves the sources live and there is no build: nothing is compared.
 */

const RUNNING_BUILD: string = import.meta.env.VITE_DMW_BUILD;

/** The served `build.json`'s id, or `null` when it is not one. */
export function buildIdOf(served: unknown): string | null {
  if (typeof served !== "object" || served === null || !("build" in served)) return null;
  return typeof served.build === "string" && served.build !== "" ? served.build : null;
}

/** A served build counts as newer only when it was read and differs from the running one. */
export function isOtherBuild(running: string, served: string | null): boolean {
  return running !== "" && served !== null && served !== running;
}

const listeners = new Set<() => void>();

/** Called once the served build is found to differ; it stays found until the page reloads. */
export function onNewerBuild(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** After an answer, the shortest time before the served build is read again: a burst of answers or
 * live messages this tab cannot read asks once, not once each (Sol, 17 Nov). */
export const READ_AGAIN_AFTER_MILLISECONDS = 10_000;

/** What the check needs: this tab's build, a read of the served one, and the clock. */
export interface BuildCheckSource {
  readonly running: string;
  /** The served build's id; `null` or a throw when it could not be read. */
  readonly read: () => Promise<string | null>;
  readonly now: () => number;
  /** Told once, when a newer build is found. */
  readonly onFound: () => void;
}

/**
 * Whether the served build is newer, bounded for every caller: one read in flight at a time, which
 * concurrent callers share; after an answer, a same build or a failed read, no new read for
 * `READ_AGAIN_AFTER_MILLISECONDS` (the answer then is `false`). A newer build found stays found
 * until the page reloads. A failed read is no evidence of a newer build, so it answers `false`, and
 * the caller keeps the error it had.
 */
export function boundedBuildCheck({ running, read, now, onFound }: BuildCheckSource): () => Promise<boolean> {
  let found = false;
  let inFlight: Promise<boolean> | null = null;
  let answeredAt = Number.NEGATIVE_INFINITY;
  const look = async (): Promise<boolean> => {
    let served: string | null;
    try {
      served = await read();
    } catch {
      served = null;
    }
    if (!isOtherBuild(running, served)) return false;
    found = true;
    onFound();
    return true;
  };
  return () => {
    if (found) return Promise.resolve(true);
    if (running === "") return Promise.resolve(false);
    if (inFlight !== null) return inFlight;
    if (now() - answeredAt < READ_AGAIN_AFTER_MILLISECONDS) return Promise.resolve(false);
    inFlight = look().finally(() => {
      inFlight = null;
      answeredAt = now();
    });
    return inFlight;
  };
}

/** Reads the served build and compares it with this tab's (`boundedBuildCheck`). */
export const servedBuildIsNewer = boundedBuildCheck({
  running: RUNNING_BUILD,
  read: async () => {
    const response = await fetch(`${import.meta.env.BASE_URL}build.json`, {
      cache: "no-store",
      credentials: "same-origin",
    });
    return response.ok ? buildIdOf(await response.json()) : null;
  },
  now: () => Date.now(),
  onFound: () => {
    for (const listener of listeners) listener();
  },
});
