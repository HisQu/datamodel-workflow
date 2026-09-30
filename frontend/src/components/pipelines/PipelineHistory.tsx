import React, { useMemo } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { createThreadApi } from "../../threads/api";
import { RecipeTask } from "../../threads/recipes";
import { useThreadList } from "../../threads/useThreadList";
import ThreadList from "../threads/ThreadList";

interface Props {
  api: ApiClient; ownerId: string; branch: string; task: RecipeTask;
  onOpenThread: (threadId: string) => void;
}

/** Discover the authorized thread audit without copying runs to a notebook store. */
export default function PipelineHistory({ api, ownerId, branch, task, onOpenThread }: Props) {
  const { t } = useTranslation();
  const threadApi = useMemo(() => createThreadApi(api), [api]);
  const list = useThreadList(threadApi, undefined, branch, task);
  const threads = list.threads.filter(thread => thread.owner_id === ownerId &&
    thread.branch === branch && thread.task === task);
  return <div className="pipelines-history app-card p-4">
    <p className="threads-hint">{t("pipelines.historyHelp")}</p>
    <ThreadList title={t("pipelines.history")} threads={threads} loading={list.loading}
      loadingMore={list.loadingMore} hasMore={list.hasMore} error={list.error}
      query={list.queryInput} onQueryChange={list.setQueryInput} onSelect={onOpenThread}
      onRetry={() => void list.reload()} onLoadMore={() => void list.loadMore()} />
  </div>;
}
