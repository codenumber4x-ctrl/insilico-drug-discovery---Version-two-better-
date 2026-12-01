import { ComingSoon } from "./Panel";

// Mol* 3D viewer: protein cartoon/surface, P2Rank pocket mesh, docked poses,
// dashed ProLIF H-bond / pi contacts. Wired with `molstar` in Milestone 2/3.
export interface MolstarViewportProps {
  structureUrl?: string;
  poseUrls?: string[];
  pocket?: { center: [number, number, number]; size: [number, number, number] };
}

export default function MolstarViewport(_: MolstarViewportProps) {
  return <ComingSoon what="Mol* 3D Viewport" milestone="Milestone 2" />;
}
