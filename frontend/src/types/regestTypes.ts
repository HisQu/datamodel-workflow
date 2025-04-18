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
    id: number;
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
    id: string;
    full_text?: string;
    header: IHeader;
    subentries?: ISubentry[];
    ontology?: IOntology;
    competency_questions?: string[];
    annotation_guideline_delta?: IAnnotationGuidelineDelta;
    hasConflicts?: boolean;
  }
  