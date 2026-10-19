import { useTranslation } from "react-i18next";
import type { ConflictLevel } from "../../../api/content/reviewDecoders";

const LEVEL_CLASS: Readonly<Record<ConflictLevel, string>> = {
  conflict: "app-chip-danger",
  check: "app-chip-warning",
  info: "app-chip-info",
};

/** A conflict level (requirements §6.10): conflict, check or info. */
export default function ConflictLevelBadge({ level }: { level: ConflictLevel }) {
  const { t } = useTranslation();
  return <span className={`app-chip ${LEVEL_CLASS[level]} px-1.5 py-0.5 text-xs`}>{t(`reviews.levels.${level}`)}</span>;
}
