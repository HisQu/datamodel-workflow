import React, { useState } from 'react';
import { XMarkIcon, InformationCircleIcon } from '@heroicons/react/24/outline';

interface VersionBumpDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onSubmit: (versionType: 'major' | 'minor' | 'patch', commitMessage: string) => void;
  currentVersion?: string;
}

const VersionBumpDialog: React.FC<VersionBumpDialogProps> = ({
  isOpen,
  onClose,
  onSubmit,
  currentVersion = 'v1.0.0'
}) => {
  const [selectedVersionType, setSelectedVersionType] = useState<'major' | 'minor' | 'patch'>('patch');
  const [commitMessage, setCommitMessage] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Calculate next version based on current version and selected type
  const calculateNextVersion = (current: string, type: 'major' | 'minor' | 'patch'): string => {
    const versionMatch = current.match(/v?(\d+)\.(\d+)\.(\d+)/);
    if (!versionMatch) return 'v1.0.0';
    
    let [, major, minor, patch] = versionMatch.map(Number);
    
    switch (type) {
      case 'major':
        return `v${major + 1}.0.0`;
      case 'minor':
        return `v${major}.${minor + 1}.0`;
      case 'patch':
        return `v${major}.${minor}.${patch + 1}`;
      default:
        return current;
    }
  };

  const nextVersion = calculateNextVersion(currentVersion, selectedVersionType);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!commitMessage.trim()) return;
    
    setIsSubmitting(true);
    try {
      await onSubmit(selectedVersionType, commitMessage.trim());
      // Reset form
      setCommitMessage('');
      setSelectedVersionType('patch');
    } finally {
      setIsSubmitting(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
      <div className="w-full max-w-md rounded-lg bg-white shadow-lg">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-gray-200 px-6 py-4">
          <h2 className="text-lg font-semibold text-gray-900">
            Neue Version erstellen
          </h2>
          <button
            onClick={onClose}
            className="rounded-md p-2 text-gray-400 hover:text-gray-500"
          >
            <XMarkIcon className="h-6 w-6" />
          </button>
        </div>

        {/* Content */}
        <form onSubmit={handleSubmit} className="px-6 py-4">
          <div className="space-y-4">
            {/* Current Version */}
            <div>
              <p className="text-sm text-gray-600">
                Aktuelle Version: <span className="font-medium">{currentVersion}</span>
              </p>
              <p className="text-sm text-gray-600">
                Neue Version: <span className="font-medium text-blue-600">{nextVersion}</span>
              </p>
            </div>

            {/* Version Type Selection */}
            <div>
              <label className="block text-sm font-medium text-gray-900 mb-3">
                Änderungstyp auswählen
              </label>
              <div className="space-y-2">
                {[
                  { 
                    value: 'patch' as const, 
                    label: 'Patch', 
                    description: 'Kleinere Korrekturen, Rechtschreibfehler',
                    example: 'v1.0.0 → v1.0.1'
                  },
                  { 
                    value: 'minor' as const, 
                    label: 'Minor', 
                    description: 'Neue Richtlinien, zusätzliche Beispiele',
                    example: 'v1.0.0 → v1.1.0'
                  },
                  { 
                    value: 'major' as const, 
                    label: 'Major', 
                    description: 'Grundlegende Änderungen der Struktur',
                    example: 'v1.0.0 → v2.0.0'
                  }
                ].map((option) => (
                  <div key={option.value} className="relative group">
                    <label className="flex items-center space-x-3 p-3 border rounded-md cursor-pointer hover:bg-gray-50">
                      <input
                        type="radio"
                        name="versionType"
                        value={option.value}
                        checked={selectedVersionType === option.value}
                        onChange={(e) => setSelectedVersionType(e.target.value as 'major' | 'minor' | 'patch')}
                        className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300"
                      />
                      <div className="flex-1">
                        <div className="flex items-center space-x-2">
                          <span className="font-medium text-gray-900">{option.label}</span>
                          <div className="relative">
                            <InformationCircleIcon className="h-4 w-4 text-gray-400" />
                            <div className="absolute left-full top-1/2 -translate-y-1/2 ml-2 w-64 hidden group-hover:block bg-gray-800 text-white text-xs rounded px-2 py-1 shadow-lg z-10">
                              <p className="font-medium">{option.description}</p>
                              <p className="text-gray-300 mt-1">Beispiel: {option.example}</p>
                            </div>
                          </div>
                        </div>
                        <p className="text-sm text-gray-500">{option.description}</p>
                      </div>
                    </label>
                  </div>
                ))}
              </div>
            </div>

            {/* Commit Message */}
            <div>
              <label htmlFor="commitMessage" className="block text-sm font-medium text-gray-900 mb-2">
                Commit-Nachricht
              </label>
              <textarea
                id="commitMessage"
                value={commitMessage}
                onChange={(e) => setCommitMessage(e.target.value)}
                placeholder="Beschreiben Sie die vorgenommenen Änderungen..."
                required
                rows={3}
                className="w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              />
              <p className="mt-1 text-sm text-gray-500">
                {commitMessage.length}/500 Zeichen
              </p>
            </div>
          </div>

          {/* Footer */}
          <div className="flex justify-end space-x-3 mt-6 pt-4 border-t border-gray-200">
            <button
              type="button"
              onClick={onClose}
              disabled={isSubmitting}
              className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50"
            >
              Abbrechen
            </button>
            <button
              type="submit"
              disabled={!commitMessage.trim() || isSubmitting}
              className="px-4 py-2 text-sm font-medium text-white bg-blue-600 border border-transparent rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {isSubmitting ? (
                <div className="flex items-center space-x-2">
                  <svg className="h-4 w-4 animate-spin" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                  </svg>
                  <span>Wird erstellt...</span>
                </div>
              ) : (
                'Version erstellen'
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default VersionBumpDialog;