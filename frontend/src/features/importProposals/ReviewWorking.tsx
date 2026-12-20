import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNow } from "../../shared/loading/clocks";

export default function ReviewWorking() {
  const { t } = useTranslation();
  const [started] = useState(() => Date.now());
  const seconds = Math.floor((useNow(1000) - started) / 1000);
  return (
    <p role="status" className="app-text-muted text-sm">
      {t("importProposals.impact.working", { seconds })}
    </p>
  );
}
