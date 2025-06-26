import React from "react";

interface CurationInfoProps {
  date: string;
  curator: string;
}

const CurationInfo: React.FC<CurationInfoProps> = ({ date, curator }) => {
  return (
    <div className="mt-4 bg-gray-50 p-4 rounded-lg">
      <h4 className="text-sm font-medium text-gray-900">Kurationsinformationen</h4>
      <div className="mt-2 text-sm text-gray-500">
        <p>Kuratiert von {curator}</p>
        <p>am {new Date(date).toLocaleDateString('de-DE')}</p>
      </div>
    </div>
  );
};

export default CurationInfo;