export interface IEntity {
  type: string;
  value: string;
  start: number;
  end: number;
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
  date?: string;
  version: string;
  annotation_versions?: string[];
  generation_placeholder?: boolean;
}

export interface IAnnotationGuidelineDelta {
  version?: string;
  changes_summary?: string;
}

export interface IRegest {
  full_text: string;
  header: IHeader;
  subentries?: Record<string, ISubentry>;
  regest_type: RegestType; // New property to determine what to display
  
  // Optional fields based on regest_type
  annotation_guideline_delta?: IAnnotationGuidelineDelta;
  curation?: {
    date: string;
    curator: string;
  };
  competency_questions?: string[];
  ontology?: IOntology;
  generation_placeholder?: boolean;
}

export type RegestType = 'raw' | 'annotated' | 'ontology';
export type RegestTypeFilter = RegestType | 'all';
export type FulltextScoringOption = "constant" | "Bm_25";

export interface IRegestaEntry {
  id: string;
  type: RegestType;
  regesta: IRegest;
  hasConflicts?: boolean;
}
