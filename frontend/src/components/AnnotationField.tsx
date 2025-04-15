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
      <h3>Annotationen</h3>
      <div>
        <strong>Header-Text:</strong> {header.text}
      </div>
      <div>
        <strong>Entities:</strong>
        <ul>
          {header.entities?.map((entity, i) => (
            <li key={i}>
              {entity.type}: {entity.value}
            </li>
          ))}
        </ul>
      </div>

      <div style={{ marginTop: "8px" }}>
        <strong>Subentries:</strong>
        {subentries.map((sub) => (
          <div key={sub.id} style={{ marginBottom: "8px" }}>
            <p>
              <strong>ID {sub.id}:</strong> {sub.text}
            </p>
            {sub.entities && sub.entities.length > 0 && (
              <ul>
                {sub.entities.map((entity, i) => (
                  <li key={i}>
                    {entity.type}: {entity.value}
                  </li>
                ))}
              </ul>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};

export default AnnotationField;
