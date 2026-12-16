"use client";

import { createContext, useContext } from "react";

export type ProjectData = {
  p: any;            // project incl. state + milestones
  evidence: any[];
  fin: any[];
  disc: any[];
  docs: any[];
  reload: () => Promise<void>;
  openRef: (id: string) => void;
};

export const ProjectCtx = createContext<ProjectData | null>(null);
export const useProject = () => useContext(ProjectCtx)!;
