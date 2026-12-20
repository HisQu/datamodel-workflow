import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { putReading, type MissingItem, type ReadingRound } from "../../../api/knowledgeData/readingRoundsApi";
import { useSubmission, type SubmissionHandle } from "../../../shared/state/useSubmission";
import { useWorkspace } from "../../../shell/workspace";
import { createAnnotationLabelOptions, type LabelListNames } from "../../annotation";
import type { TextComments } from "../../sources";
import { sendable } from "./rerunMessage";
import { useShownSeconds } from "./visibleSeconds";

/** A reader's comments on one round document: drawn on its text, listed beside it, saved as they change. */
export interface ReaderComments {
  readonly entries: readonly MissingItem[];
  /** Drawn on the text, where marking words adds one. */
  readonly layer: TextComments;
  /** The comment shown in the text, by its index; `null` for none. */
  readonly chosen: number | null;
  readonly choose: (index: number | null) => void;
  /** Changes a comment while it is typed; `save` keeps it. */
  readonly change: (index: number, update: Partial<MissingItem>) => void;
  readonly save: (entries: readonly MissingItem[]) => void;
  /** The list as it is now, typing included, for sending it. */
  readonly latest: () => readonly MissingItem[];
  readonly saving: SubmissionHandle;
}

/** A comment on no words in particular, added from the list. */
export const GENERAL_COMMENT: MissingItem = { description: "", quote: "", place: null, slotType: "" };

/**
 * The owner of a reader's comments on a round document (the owner, 15 Dec: "so we have basiaclly a scolection of
 * comments"): the list, saved whole as it changes, and the time the document is shown added to it.
 */
export function useReaderComments(
  round: ReadingRound,
  item: number,
  own: readonly MissingItem[],
  slots: LabelListNames | null,
): ReaderComments {
  const { t } = useTranslation();
  const [entries, setEntries] = useState<readonly MissingItem[]>(own);
  const [chosen, choose] = useState<number | null>(null);
  const saving = useSubmission();
  const current = useRef(entries);
  useEffect(() => {
    current.current = entries;
  }, [entries]);
  // The time shown is added, with the list as it is, whenever the person stops seeing the document.
  const saveSeconds = useCallback(
    (seconds: number) => {
      void putReading(round.roundId, item, current.current.filter(sendable), seconds).catch(() => undefined);
    },
    [round.roundId, item],
  );
  useShownSeconds(useWorkspace().isActive, saveSeconds);
  // Each save sends the whole list as it is then; one asked for while another runs follows it, so none is lost.
  const { run } = saving;
  const waiting = useRef(false);
  const flush = useCallback(
    function flushList(): void {
      void run(() => putReading(round.roundId, item, current.current.filter(sendable), 0)).then((ran) => {
        if (!ran) {
          waiting.current = true;
          return;
        }
        if (waiting.current) {
          waiting.current = false;
          flushList();
        }
      });
    },
    [run, round.roundId, item],
  );
  const save = useCallback(
    (next: readonly MissingItem[]) => {
      current.current = next;
      setEntries(next);
      flush();
    },
    [flush],
  );
  const change = (index: number, update: Partial<MissingItem>) => {
    setEntries((list) => list.map((entry, other) => (other === index ? { ...entry, ...update } : entry)));
  };
  const kinds = useMemo(() => {
    const keys = [...(slots?.labels.keys() ?? [])];
    return { labelNames: slots?.labels ?? new Map<string, string>(), labelOptions: createAnnotationLabelOptions(keys) };
  }, [slots]);
  const layer = useMemo(
    (): TextComments => ({
      comments: entries.flatMap((entry, index) =>
        entry.place === null
          ? []
          : [
              {
                index,
                annotation: {
                  label: entry.slotType,
                  quote: entry.quote,
                  start: entry.place.start,
                  end: entry.place.end,
                  note: entry.description,
                  segment: "",
                },
              },
            ],
      ),
      kinds,
      chosen,
      kindLabel: t("data.readingRounds.slotType"),
      noteLabel: t("data.readingRounds.missingDescription"),
      addLabel: t("data.readingRounds.addComment"),
      onAdd: ({ start, end, quote, kind, note }) => {
        save([...current.current, { description: note, quote, place: { start, end }, slotType: kind }]);
      },
    }),
    [entries, kinds, chosen, t, save],
  );
  return { entries, layer, chosen, choose, change, save, latest: () => current.current, saving };
}
