import React from "react";

interface TextFieldProps {
  text: string;
}

const TextField: React.FC<TextFieldProps> = ({ text }) => {
  return (
    <div>
      <h3>Textfeld</h3>
      <div>{text}</div>
    </div>
  );
};

export default TextField;
