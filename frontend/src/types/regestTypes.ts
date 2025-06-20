export interface IEntity {
  type: string;
  value: string;
}

export interface IHeader {
  text: string;
  entities?: IEntity[];
  embedding?: number[];
}

export interface ISubentry {
  id: number; // remove later
  text: string;
  entities?: IEntity[];
  embedding?: number[];
}

export interface IOntology {
  explanation: string;
  tbox: string;
  abox: string;
}

export interface IAnnotationGuidelineDelta {
  version?: string;
  changes_summary?: string;
}

// Base Regest type
export interface IBaseRegest {
  full_text: string;
  header: IHeader;
  subentries?: Record<string, ISubentry>;
}

// Annotated Regest type
export interface IAnnotatedRegest extends Omit<IBaseRegest, 'header' | 'subentries'> {
  header: IHeader;
  subentries?: Record<string, ISubentry>;
  annotation_guideline_delta: IAnnotationGuidelineDelta;
  curation?: {
    status: string;
    timestamp: string;
    curator: string;
  };
  competency_questions?: string[];
}

// Ontology Regest type
export interface IOntologyRegest extends IAnnotatedRegest {
  ontology: IOntology;
}

export type RegestType = 'raw' | 'annotated' | 'ontology';

export interface IRegestaEntry {
  id: string;
  type: RegestType;
  regesta: IBaseRegest | IAnnotatedRegest | IOntologyRegest;
  hasConflicts?: boolean;
}