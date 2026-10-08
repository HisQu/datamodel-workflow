import React, { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { RegestTypeFilter } from "../types/regestTypes";
import ModalShell from "./ui/ModalShell";
import AppButton from "./ui/AppButton";
import { FORM_LABEL_CLASS, FORM_SELECT_CLASS } from "./ui/formStyles";

interface FilterProps {
  isOpen: boolean;
  onClose: () => void;
  onApplyFilters: (filters: FilterSettings) => void;
  currentTypes: RegestTypeFilter;
  currentSortBy?: "id" | "created_at" | "version";
}

export interface FilterSettings {
  type: RegestTypeFilter;
  sortBy: "id" | "created_at" | "version";
}

const Filter: React.FC<FilterProps> = ({
  isOpen,
  onClose,
  onApplyFilters,
  currentTypes,
  currentSortBy = "id",
}) => {
  const { t } = useTranslation();
  const [selectedType, setSelectedType] = useState<RegestTypeFilter>("all");
  const [sortBy, setSortBy] = useState<"id" | "created_at" | "version">("id");

  useEffect(() => {
    setSelectedType(currentTypes);
    setSortBy(currentSortBy);
  }, [currentTypes, currentSortBy]);

  if (!isOpen) return null;

  return (
    <ModalShell
      title={t("filter.title")}
      onClose={onClose}
      size="md"
      bodyClassName="space-y-6 px-6 py-5"
      footer={
        <div className="flex justify-end gap-3">
          <AppButton onClick={onClose} variant="secondary">{t("common.cancel")}</AppButton>
          <AppButton onClick={() => onApplyFilters({ type: selectedType, sortBy })} variant="primary">
            {t("filter.apply")}
          </AppButton>
        </div>
      }
    >
      <div>
        <label className={FORM_LABEL_CLASS}>{t("filter.regestType")}</label>
        <select
          value={selectedType}
          onChange={(e) => setSelectedType(e.target.value as RegestTypeFilter)}
          className={`mt-2 ${FORM_SELECT_CLASS}`}
        >
          <option value="all">{t("filter.type.all")}</option>
          <option value="raw">{t("filter.type.raw")}</option>
          <option value="annotated">{t("filter.type.annotated")}</option>
          <option value="ontology">{t("filter.type.ontology")}</option>
        </select>
      </div>

      <div>
        <label className={FORM_LABEL_CLASS}>{t("filter.sortBy")}</label>
        <select
          value={sortBy}
          onChange={(e) => setSortBy(e.target.value as "id" | "created_at" | "version")}
          className={`mt-2 ${FORM_SELECT_CLASS}`}
        >
          <option value="id">{t("filter.sort.id")}</option>
          <option value="created_at">{t("filter.sort.created_at")}</option>
          <option value="version">{t("filter.sort.version")}</option>
        </select>
      </div>
    </ModalShell>
  );
};

export default Filter;
