import { useTranslation } from "react-i18next";
import MemoryCatalogue from "./MemoryCatalogue";

/**
 * `/profile/memories`: the signed-in person's memories in every project they can open, what they
 * kept and what their agents saved for them (memory.md MEM-7, WA-8). Every memory is its
 * owner's alone (J-01 (a)); here they manage them, deleting included. Like the rest of the
 * profile it stands outside every project (`ROUTE_SCOPES`), so it needs none chosen.
 */
export default function MyMemoriesPage() {
  const { t } = useTranslation();
  return (
    <div className="w-full max-w-3xl space-y-4">
      <header className="space-y-1">
        <h1 className="app-title text-xl font-semibold">{t("memories.mine.title")}</h1>
        <p className="app-text-muted max-w-prose text-sm">{t("memories.mine.explanation")}</p>
      </header>
      <MemoryCatalogue />
    </div>
  );
}
