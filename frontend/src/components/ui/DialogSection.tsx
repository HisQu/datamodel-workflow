import React from "react";

interface DialogSectionProps {
  title: string;
  description?: string;
  className?: string;
  children: React.ReactNode;
}

export default function DialogSection({
  title,
  description,
  className = "",
  children,
}: DialogSectionProps) {
  return (
    <section className={`rounded-lg border border-gray-200 p-4 ${className}`}>
      <h3 className="mb-3 text-lg font-semibold text-gray-800">{title}</h3>
      {description ? <p className="mb-3 text-sm text-gray-600">{description}</p> : null}
      {children}
    </section>
  );
}

