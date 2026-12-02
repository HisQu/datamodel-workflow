import { allowProcessTrees, killEveryProcessTree, liveProcessTreeCount } from "../childProcess/processTree.js";
import type { Logger } from "../logging/logger.js";

/**
 * How long a stopped connector may take to end its turns, sessions and programs (E1, 26 Nov:
 * Quit left `run --tray` and a hung adapter running). Below the tray's 10 s, after which it
 * kills the connector alone, so that the connector ends its own programs first.
 */
export const stopDeadlineMilliseconds = 7000;
/** How long the last step waits for the killed programs to exit. */
const killWaitMilliseconds = 2000;

export interface BoundedEnd {
  /** The stop was asked for: from now on the run has `stopDeadlineMilliseconds` to end. */
  start(): void;
  /** The run ended: no program starts any more, and those nothing waited for, such as a probe's adapter, are ended. */
  finished(): Promise<void>;
}

/**
 * Bounds the one stop path of `run`. Past the deadline the end is overdue: every program the
 * connector started is killed with its tree and the process exits, whatever it still waited for.
 * Once the run ended, the deadline no longer keeps the process alive, but still ends one that
 * something else keeps alive.
 */
export function boundedEnd(logger: Logger, exit: (code: number) => void = (code) => { process.exit(code); }): BoundedEnd {
  // A full disk never keeps the connector from ending: a log line that fails is skipped.
  const log = (level: "info" | "warn" | "error", event: string, fields: Record<string, number>): void => {
    try {
      logger.log(level, event, fields);
    } catch {
      // Nothing to tell it to.
    }
  };
  const endPrograms = async (): Promise<void> => {
    const left = await killEveryProcessTree(killWaitMilliseconds);
    if (left > 0) log("error", "connector_programs_not_ended", { programs_running: left });
  };
  let timer: NodeJS.Timeout | null = null;
  allowProcessTrees(true);
  return {
    start: () => {
      if (timer !== null) return;
      timer = setTimeout(() => {
        log("warn", "connector_stop_overdue", { programs_running: liveProcessTreeCount() });
        void endPrograms().finally(() => { exit(0); });
      }, stopDeadlineMilliseconds);
    },
    finished: async () => {
      timer?.unref();
      const running = liveProcessTreeCount();
      if (running > 0) log("info", "connector_ending_programs", { programs_running: running });
      await endPrograms();
    },
  };
}
