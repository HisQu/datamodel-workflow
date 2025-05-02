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

export interface IRegesta {
  full_text?: string;
  header: IHeader;
  subentries?: Record<string, ISubentry>; 
  ontology?: IOntology;
  competency_questions?: string[];
  annotation_guideline_delta?: IAnnotationGuidelineDelta;
}

export interface IRegestaEntry {
    id: string;
    regesta: IRegesta;
    hasConflicts?: boolean; 
}