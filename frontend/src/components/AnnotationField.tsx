import React from "react";
import { IHeader, ISubentry } from "../types/regestTypes";
import { ChevronDownIcon, ChevronUpIcon } from "@heroicons/react/20/solid";

interface AnnotationFieldProps {
  header: IHeader;
  subentries: ISubentry[];
}


const AnnotationField: React.FC<AnnotationFieldProps> = ({
  header,
  subentries,
}) => {
  const [headerExpanded, setHeaderExpanded] = React.useState(false);
  const toggleHeader = () => setHeaderExpanded(!headerExpanded);

  const [subentryExpanded, setSubentryExpanded] = React.useState(false);
  const toggleSubentry = () => setSubentryExpanded(!subentryExpanded);

  return (
    <div>
      <div className="px-4 sm:px-0">
        <h3 className="text-base font-semibold text-gray-900">Annotations</h3>
      </div>
      
      <div className="mt-6 border-t border-gray-100">
        <dl className="divide-y divide-gray-100">
          {/* Header */}
          <div className="px-4 py-6 sm:px-0">
            <dt className="text-sm font-medium text-gray-900 flex items-center gap-1 flex-wrap">Header</dt>
            <dd className="mt-1 text-sm text-gray-500">
              <div className="flex items-center gap-1 flex-wrap">
                <span>{header.text}</span>
                {header.entities && header.entities.length > 0 && (
                  <button
                    type="button"
                    onClick={toggleHeader}
                    className="flex items-center gap-1 px-1 py-0.5 rounded-full bg-gray-100 hover:bg-gray-200"
                    >
                    {headerExpanded ? (
                      <>
                      <span>[Collapse]</span>
                      <ChevronUpIcon className="h-5 w-5 text-gray-500" />
                      </> 
                    ) : (
                      <>
                      <span>[Expand]</span>
                      <ChevronDownIcon className="h-5 w-5 text-gray-500" />
                      </>
                    )}
                    </button>
                )}
              </div>
            </dd>
            {/* Entities in Header, visible only when expanded */}
            {header.entities && header.entities.length > 0 && headerExpanded && (
              <div className="mt-4">
                <table className="min-w-full divide-y divide-gray-300">
                  <thead>
                    <tr>
                      <th className="py-3.5 pl-4 pr-3 text-left text-sm font-semibold text-gray-900">Entity</th>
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
              <dd className="mt-1 text-sm text-gray-500">
                <div className="flex items-center gap-1 flex-wrap">
                  <span>{sub.text}</span>
                    {sub.entities && sub.entities.length > 0 && (
                      <button
                        type="button"
                        onClick={toggleSubentry}
                        className="flex items-center gap-1 px-1 py-0.5 rounded-full bg-gray-100 hover:bg-gray-200"
                        >
                        {subentryExpanded ? (
                          <>
                          <span>[Collapse]</span>
                          <ChevronUpIcon className="h-5 w-5 text-gray-500" />
                          </> 
                        ) : (
                          <>
                          <span>[Expand]</span>
                          <ChevronDownIcon className="h-5 w-5 text-gray-500" />
                          </>
                        )}
                      </button>
                    )}
                </div>
              </dd>
              {sub.entities && sub.entities.length > 0 && subentryExpanded && (
                <div className="mt-4">
                  <table className="min-w-full divide-y divide-gray-300">
                    <thead>
                      <tr>
                        <th className="py-3.5 pl-4 pr-3 text-left text-sm font-semibold text-gray-900">Entity</th>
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