import type { Ref } from "react";
import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import { useWithin } from "../../../shared/loading/clocks";
import { useLiveConnectionState, useThreadLiveClient } from "../live/threadLiveContext";

/** A drop shorter than this, as most are, says nothing (PRV-195). */
const SHORT_DROP_MILLISECONDS = 10_000;

/** That no live connection reaches the server, in the words of `text`, with a way to try again. */
export default function NoLiveConnection({ text }: { text: string }) {
  const { t } = useTranslation();
  const client = useThreadLiveClient();
  const connection = useLiveConnectionState();
  return (
    <StatusMessage tone="warning">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span>{text}</span>
        {/* A try under way needs no second one. */}
        {connection.status === "connecting" ? null : (
          <AppButton
            variant="secondary"
            size="xs"
            onClick={() => {
              client.retryNow();
            }}
          >
            {t("errors.retry")}
          </AppButton>
        )}
      </div>
    </StatusMessage>
  );
}

/**
 * Mounted while no live connection is open: once that has lasted, it says that the entries shown may be out of date
 * (threads.md T-15). It stays in view over the log, since a Run opens at its end.
 */
export function EntriesMayBeOutOfDate({ noticeRef }: { noticeRef: Ref<HTMLDivElement> }) {
  const { t } = useTranslation();
  const shortDrop = useWithin(SHORT_DROP_MILLISECONDS);
  return shortDrop ? null : (
    <div ref={noticeRef} role="status" className="sticky top-0 z-10">
      <NoLiveConnection text={t("threads.log.notLive")} />
    </div>
  );
}
