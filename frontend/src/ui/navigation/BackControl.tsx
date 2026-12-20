import { ChevronLeftIcon } from "@heroicons/react/20/solid";
import { useTranslation } from "react-i18next";

/** The one look of a step back ("Zurück"): a detour page's (F87) and a page's own jumps' (#266). */
export default function BackControl({
  onBack,
  title,
  keyShortcuts,
}: {
  readonly onBack: () => void;
  readonly title?: string;
  readonly keyShortcuts?: string;
}) {
  const { t } = useTranslation();
  return (
    <button
      type="button"
      className="app-action-link-muted -ml-1 inline-flex items-center gap-0.5 rounded px-1 py-0.5 text-sm"
      title={title}
      aria-keyshortcuts={keyShortcuts}
      onClick={onBack}
    >
      <ChevronLeftIcon className="h-4 w-4" aria-hidden="true" />
      {t("shell.back")}
    </button>
  );
}
