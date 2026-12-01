import { useQuery } from "@tanstack/react-query";

import { api, type Project } from "./client";

const DEFAULT_NAME = "Workbench";

// Ensures a single default project exists and returns it. Multi-project
// management UI can come later; for now the workbench operates in one project.
export function useDefaultProject() {
  return useQuery<Project>({
    queryKey: ["default-project"],
    queryFn: async () => {
      const projects = await api.listProjects();
      const existing = projects.find((p) => p.name === DEFAULT_NAME) ?? projects[0];
      if (existing) return existing;
      return api.createProject({ name: DEFAULT_NAME, description: "Default workbench project." });
    },
    staleTime: Infinity,
  });
}
