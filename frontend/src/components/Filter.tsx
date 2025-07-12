import React, { useEffect, useState } from 'react';
import { XMarkIcon } from '@heroicons/react/20/solid';
import { RegestType } from '../types/regestTypes';

interface FilterProps {
  isOpen: boolean;
  onClose: () => void;
  onApplyFilters: (filters: FilterSettings) => void;
  currentTypes: RegestType[];
}

export interface FilterSettings {
  types: RegestType[];
  sortBy: 'id' | 'date' | 'version';
}

const Filter: React.FC<FilterProps> = ({ isOpen, onClose, onApplyFilters, currentTypes }) => {
  const [selectedTypes, setSelectedTypes] = useState<RegestType[]>(['raw', 'annotated', 'ontology']);
  const [sortBy, setSortBy] = useState<'id' | 'date' | 'version'>('id');

  useEffect(() => {
    setSelectedTypes(currentTypes);
  }, [currentTypes]);

  if (!isOpen) return null;

  const toggleType = (type: RegestType) => {
  setSelectedTypes((prev) =>
    prev.includes(type)
      ? prev.filter((t) => t !== type)
      : [...prev, type]
  );
};

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
      <div className="w-full max-w-md rounded-lg bg-white p-6 shadow-lg">
        {/* Header */}
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-gray-900">Filter Regeste</h2>
          <button
            onClick={onClose}
            className="rounded-md p-2 text-gray-400 hover:text-gray-500"
          >
            <XMarkIcon className="h-5 w-5" />
          </button>
        </div>

        {/* Filter Content */}
        <div className="space-y-6">
          {/* Regest Types */}
          <div>
            <label className="text-sm font-medium text-gray-700">Regest Typen</label>
            <div className="mt-2 space-y-2">
              <label className="flex items-center">
                <input
                    type="checkbox"
                    checked={selectedTypes.includes('raw')}
                    onChange={() => toggleType('raw')}
                    className="rounded border-gray-300 text-indigo-600"
                />
                <span className="ml-2 text-sm text-gray-600">Rohtext Regeste</span>
              </label>
              <label className="flex items-center">
                <input
                    type="checkbox"
                    checked={selectedTypes.includes('annotated')}
                    onChange={() => toggleType('annotated')}
                    className="rounded border-gray-300 text-indigo-600"
                />
                <span className="ml-2 text-sm text-gray-600">Annotierte Regeste</span>
              </label>
              <label className="flex items-center">
                <input
                    type="checkbox"
                    checked={selectedTypes.includes('ontology')}
                    onChange={() => toggleType('ontology')}
                    className="rounded border-gray-300 text-indigo-600"
                />
                <span className="ml-2 text-sm text-gray-600">Ontologie Regeste</span>
              </label>
            </div>
          </div>

          {/* Sort Options */}
          <div>
            <label className="text-sm font-medium text-gray-700">Sortieren nach</label>
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as 'id' | 'date' | 'version')}
              className="mt-2 block w-full rounded-md border-gray-300 py-2 pl-3 pr-10 text-base focus:border-indigo-500 focus:outline-none focus:ring-indigo-500 sm:text-sm"
            >
              <option value="id">Regest ID</option>
              <option value="date">Datum</option>
              <option value="version">Version</option>
            </select>
          </div>
        </div>

        {/* Actions */}
        <div className="mt-6 flex justify-end space-x-3">
          <button
            onClick={onClose}
            className="rounded-md border border-gray-300 px-4 py-2 text-sm text-gray-700 hover:bg-gray-50"
          >
            Abbrechen
          </button>
          <button
            onClick={() => onApplyFilters({ types: selectedTypes, sortBy })}
            className="rounded-md bg-indigo-600 px-4 py-2 text-sm text-white hover:bg-indigo-500"
          >
            Anwenden
          </button>
        </div>
      </div>
    </div>
  );
};

export default Filter;