import { useAuth } from "../auth/AuthContext";
import { useInbox } from "../discussions/useDiscussionData";
import AppButton from "../components/ui/AppButton";
import ThreadStatusBadge from "../components/threads/ThreadStatusBadge";
import { useTranslation } from "react-i18next";

export default function RelatedThreads({ documentId, branch, activeId, onSelect, onNew }: {
  documentId: string; branch: string; activeId?: string; onSelect: (id: string) => void; onNew: () => void;
}) {
  const { userId } = useAuth();
  const { t } = useTranslation();
  const threads = useInbox(userId ?? "", { document_id: documentId, branch, limit: 50 });
  const items = Array.from(new Map(threads.data?.pages.flatMap(page => page.items).map(item => [item._id, item])).values());
  return <aside className="application-related-threads app-surface p-4 space-y-3" aria-label={t("threads.forRecord", { id: documentId })}>
    <header className="flex items-center justify-between"><h2 className="font-semibold">{t("threads.view")}</h2>
      <AppButton size="xs" onClick={onNew}>{t("threads.new")}</AppButton></header>
    {threads.error && <p role="alert">{threads.error.message}</p>}
    {threads.isPending && <p role="status">{t("common.loading")}</p>}
    {items.map(thread => <button type="button" key={thread._id} aria-current={activeId === thread._id ? "true" : undefined}
      className={`app-nav-item block w-full p-3 text-left ${activeId === thread._id ? "app-nav-item-active" : ""}`} onClick={() => onSelect(thread._id)}>
      <strong className="block">{thread.intent_preview || thread.message_preview || thread.recipe_id}</strong>
      <ThreadStatusBadge status={thread.status} compact />
    </button>)}
    {threads.hasNextPage && <AppButton size="sm" disabled={threads.isFetchingNextPage}
      onClick={() => void threads.fetchNextPage()}>{t("threads.loadMore")}</AppButton>}
  </aside>;
}
