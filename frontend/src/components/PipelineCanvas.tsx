import { ComingSoon } from "./Panel";

// React Flow DAG editor with Human Gate nodes. Wired with `reactflow` in
// Milestone 4.
export interface PipelineCanvasProps {
  dag?: { nodes: unknown[]; edges: unknown[] };
  onChange?: (dag: { nodes: unknown[]; edges: unknown[] }) => void;
}

export default function PipelineCanvas(_: PipelineCanvasProps) {
  return <ComingSoon what="Pipeline DAG Canvas (React Flow)" milestone="Milestone 4" />;
}
