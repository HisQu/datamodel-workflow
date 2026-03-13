import React, { useEffect, useState } from "react";
import { XMarkIcon } from "@heroicons/react/20/solid";
import { useTranslation } from "react-i18next";
import { RegestType } from "../types/regestTypes";

interface FilterProps {
  isOpen: boolean;
  onClose: () => void;
  onApplyFilters: (filters: FilterSettings) => void;
  currentTypes: RegestType;
  currentSortBy?: "id" | "created_at" | "version";
}

export interface FilterSettings {
  type: RegestType;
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
  const [selectedType, setSelectedType] = useState<RegestType>("raw");
  const [sortBy, setSortBy] = useState<"id" | "created_at" | "version">("id");

  useEffect(() => {
    setSelectedType(currentTypes);
    setSortBy(currentSortBy);
  }, [currentTypes, currentSortBy]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
      <div className="w-full max-w-md rounded-lg bg-white p-6 shadow-lg">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-semibold text-gray-900">{t("filter.title")}</h2>
          <button onClick={onClose} className="rounded-md p-2 text-gray-400 hover:text-gray-500">
            <XMarkIcon className="h-5 w-5" />
          </button>
        </div>

        <div className="space-y-6">
          <div>
            <label className="text-sm font-medium text-gray-700">{t("filter.regestType")}</label>
            <select
              value={selectedType}
              onChange={(e) => setSelectedType(e.target.value as RegestType)}
              className="mt-2 block w-full rounded-md border-gray-300 py-2 pl-3 pr-10 text-base focus:border-indigo-500 focus:outline-none focus:ring-indigo-500 sm:text-sm"
            >
              <option value="raw">{t("filter.type.raw")}</option>
              <option value="annotated">{t("filter.type.annotated")}</option>
              <option value="ontology">{t("filter.type.ontology")}</option>
            </select>
          </div>

          <div>
            <label className="text-sm font-medium text-gray-700">{t("filter.sortBy")}</label>
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as "id" | "created_at" | "version")}
              className="mt-2 block w-full rounded-md border-gray-300 py-2 pl-3 pr-10 text-base focus:border-indigo-500 focus:outline-none focus:ring-indigo-500 sm:text-sm"
            >
              <option value="id">{t("filter.sort.id")}</option>
              <option value="created_at">{t("filter.sort.created_at")}</option>
              <option value="version">{t("filter.sort.version")}</option>
            </select>
          </div>
        </div>

        <div className="mt-6 flex justify-end space-x-3">
          <button
            onClick={onClose}
            className="rounded-md border border-gray-300 px-4 py-2 text-sm text-gray-700 hover:bg-gray-50"
          >
            {t("common.cancel")}
          </button>
          <button
            onClick={() => onApplyFilters({ type: selectedType, sortBy })}
            className="rounded-md bg-indigo-600 px-4 py-2 text-sm text-white hover:bg-indigo-500"
          >
            {t("filter.apply")}
          </button>
        </div>
      </div>
    </div>
  );
};

export default Filter;
