import { useMemo } from "react";
import ReactFlow, {
  Background,
  Controls,
  Handle,
  Position,
  type Edge,
  type Node,
  type NodeProps,
} from "reactflow";
import "reactflow/dist/style.css";

export interface DagNode {
  id: string;
  tool: string;
  params?: Record<string, unknown>;
}
export interface Dag {
  nodes: DagNode[];
  edges: { source: string; target: string }[];
}

export interface PipelineCanvasProps {
  dag: Dag;
  nodeStatus?: Record<string, string>;
  nodeOutputs?: Record<string, Record<string, unknown>>;
  pausedNode?: string | null;
  candidates?: number;
  onApproveGate?: (nodeId: string) => void;
}

const STATUS_COLOR: Record<string, string> = {
  done: "#22c55e",
  failed: "#ef4444",
  awaiting_gate: "#f59e0b",
  running: "#38bdf8",
  pending: "#475569",
};

interface NodeData {
  tool: string;
  status: string;
  output?: string;
  isGate: boolean;
  paused: boolean;
  candidates: number;
  onApprove?: () => void;
}

function StepNode({ data }: NodeProps<NodeData>) {
  const color = STATUS_COLOR[data.status] ?? STATUS_COLOR.pending;
  return (
    <div
      style={{
        minWidth: 168,
        borderRadius: 10,
        border: `1px solid ${data.status === "pending" ? "#1f2937" : color}`,
        background: "#111827",
        boxShadow: data.paused ? `0 0 0 3px ${color}33` : "none",
        padding: "10px 12px",
        fontSize: 12.5,
        color: "#e5e7eb",
      }}
    >
      <Handle type="target" position={Position.Left} style={{ background: "#334155" }} />
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
        <span style={{ fontWeight: 600 }}>
          {data.isGate ? "⏸ Human Gate" : data.tool}
        </span>
        <span style={{ width: 8, height: 8, borderRadius: "50%", background: color, flexShrink: 0 }} />
      </div>
      <div style={{ marginTop: 3, fontSize: 10.5, color: "#9ca3af", textTransform: "uppercase", letterSpacing: ".04em" }}>
        {data.status.replace("_", " ")}
      </div>
      {data.output && (
        <div style={{ marginTop: 5, fontSize: 10.5, color: "#6b7280", fontFamily: "ui-monospace,monospace" }}>
          {data.output}
        </div>
      )}
      {data.paused && data.onApprove && (
        <button
          onClick={data.onApprove}
          style={{
            marginTop: 8, width: "100%", border: "none", borderRadius: 6,
            background: "#22c55e", color: "#04140a", fontWeight: 600, fontSize: 11,
            padding: "5px 8px", cursor: "pointer",
          }}
        >
          Approve {data.candidates} &amp; Resume
        </button>
      )}
      <Handle type="source" position={Position.Right} style={{ background: "#334155" }} />
    </div>
  );
}

const nodeTypes = { step: StepNode };

export default function PipelineCanvas({
  dag,
  nodeStatus = {},
  nodeOutputs = {},
  pausedNode,
  candidates = 0,
  onApproveGate,
}: PipelineCanvasProps) {
  const { nodes, edges } = useMemo(() => {
    // Topological-ish left-to-right layout by position in the node list.
    const order = dag.nodes.map((n) => n.id);
    const nodes: Node<NodeData>[] = dag.nodes.map((n, i) => {
      const out = nodeOutputs[n.id];
      const outStr = out
        ? Object.entries(out).map(([k, v]) => `${k}: ${v}`).join("  ")
        : undefined;
      return {
        id: n.id,
        type: "step",
        position: { x: order.indexOf(n.id) * 230, y: 40 + (i % 2) * 20 },
        data: {
          tool: n.tool,
          status: nodeStatus[n.id] ?? "pending",
          output: outStr,
          isGate: n.tool === "gate",
          paused: pausedNode === n.id,
          candidates,
          onApprove: onApproveGate ? () => onApproveGate(n.id) : undefined,
        },
      };
    });
    const edges: Edge[] = dag.edges.map((e, i) => {
      const done = nodeStatus[e.source] === "done";
      return {
        id: `e${i}`,
        source: e.source,
        target: e.target,
        animated: nodeStatus[e.source] === "running" || nodeStatus[e.target] === "running",
        style: { stroke: done ? "#22c55e" : "#334155", strokeWidth: 2 },
      };
    });
    return { nodes, edges };
  }, [dag, nodeStatus, nodeOutputs, pausedNode, candidates, onApproveGate]);

  return (
    <div style={{ height: "100%", width: "100%" }}>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        fitView
        fitViewOptions={{ padding: 0.25 }}
        proOptions={{ hideAttribution: true }}
        nodesDraggable
        nodesConnectable={false}
        elementsSelectable={false}
      >
        <Background color="#1f2937" gap={18} />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
}
