import { useState } from "react";
import { useTranslation } from "react-i18next";
import { CONFLICT_LEVELS } from "../../../api/content/reviewDecoders";
import Chip from "../../../ui/feedback/Chip";
import ExpandableSection from "../../../ui/layout/ExpandableSection";
import ConflictLevelBadge from "../page/ConflictLevelBadge";

/**
 * What each kind of finding means for the merge, where the kinds show (3 Dec, IM-DATA-MODEL; Johannes, 11:12: "was ist
 * ein Konflikt, i need to udnerstand that when looking ath the merge page"). The words follow module B's merge rules
 * (`content/reviews/rules.py`): a block must be fixed, a conflict needs the one confirmation, the rest is only shown.
 */
export default function LevelMeanings() {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  return (
    <ExpandableSection
      title={t("reviews.levels.meanings")}
      expanded={open}
      onToggle={() => {
        setOpen((shown) => !shown);
      }}
    >
      <dl className="space-y-2 text-sm">
        <div>
          <dt>
            <Chip tone="danger">{t("reviews.levels.blocks")}</Chip>
          </dt>
          <dd className="mt-0.5">{t("reviews.levels.blocksMeaning")}</dd>
        </div>
        {CONFLICT_LEVELS.map((level) => (
          <div key={level}>
            <dt>
              <ConflictLevelBadge level={level} />
            </dt>
            <dd className="mt-0.5">{t(`reviews.levels.${level}Meaning`)}</dd>
          </div>
        ))}
      </dl>
    </ExpandableSection>
  );
}
