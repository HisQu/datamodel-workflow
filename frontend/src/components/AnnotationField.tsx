import React from "react";
import { IHeader, ISubentry } from "../types/regestTypes";

interface AnnotationFieldProps {
  header: IHeader;
  subentries: ISubentry[];
}

const AnnotationField: React.FC<AnnotationFieldProps> = ({
  header,
  subentries,
}) => {
  return (
    <div>
      <div className="px-4 sm:px-0">
        <h3 className="text-base font-semibold text-gray-900">Annotationen</h3>
      </div>
      
      <div className="mt-6 border-t border-gray-100">
        <dl className="divide-y divide-gray-100">
          {/* Header Section */}
          <div className="px-4 py-6 sm:px-0">
            <dt className="text-sm font-medium text-gray-900">Header</dt>
            <dd className="mt-1 text-sm text-gray-500">{header.text}</dd>
            
            {header.entities && header.entities.length > 0 && (
              <div className="mt-4">
                <table className="min-w-full divide-y divide-gray-300">
                  <thead>
                    <tr>
                      <th className="py-3.5 pl-4 pr-3 text-left text-sm font-semibold text-gray-900">Type</th>
                      <th className="px-3 py-3.5 text-left text-sm font-semibold text-gray-900">Value</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-200">
                    {header.entities.map((entity, i) => (
                      <tr key={i}>
                        <td className="whitespace-nowrap py-4 pl-4 pr-3 text-sm font-medium text-gray-900">
                          {entity.type}
                        </td>
                        <td className="whitespace-nowrap px-3 py-4 text-sm text-gray-500">
                          {entity.value}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Subentries */}
          {subentries.map((sub) => (
            <div key={sub.id} className="px-4 py-6 sm:px-0">
              <dt className="text-sm font-medium text-gray-900">
                Subentry {sub.id}
              </dt>
              <dd className="mt-1 text-sm text-gray-500">{sub.text}</dd>
              
              {sub.entities && sub.entities.length > 0 && (
                <div className="mt-4">
                  <table className="min-w-full divide-y divide-gray-300">
                    <thead>
                      <tr>
                        <th className="py-3.5 pl-4 pr-3 text-left text-sm font-semibold text-gray-900">Type</th>
                        <th className="px-3 py-3.5 text-left text-sm font-semibold text-gray-900">Value</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-200">
                      {sub.entities.map((entity, i) => (
                        <tr key={i}>
                          <td className="whitespace-nowrap py-4 pl-4 pr-3 text-sm font-medium text-gray-900">
                            {entity.type}
                          </td>
                          <td className="whitespace-nowrap px-3 py-4 text-sm text-gray-500">
                            {entity.value}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          ))}
        </dl>
      </div>
    </div>
  );
};

export default AnnotationField;