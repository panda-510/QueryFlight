import { useState } from "react";
import type { PlanNode } from "@/lib/plans-api";

export function PlanTree({ root }: { root: PlanNode }) {
  const [selected, setSelected] = useState<string | null>(null);
  function render(node: PlanNode): React.ReactNode {
    return (
      <li
        key={node.node_id}
        id={node.node_id}
        className="min-w-0 border-l pl-3"
      >
        <button
          className="w-full rounded p-3 text-left hover:bg-accent focus-visible:outline-primary"
          onClick={() => setSelected(node.node_id)}
          aria-pressed={selected === node.node_id}
        >
          <strong>{node.parallel_aware && node.node_type === "Seq Scan" ? "Parallel Seq Scan" : node.node_type}</strong>
          {node.workers_planned != null && <span> · {node.workers_planned} workers planned</span>} ·{" "}
          {node.relation ?? node.index_name ?? "plan operation"}
          <span className="block break-words text-xs text-muted-foreground">
            Estimated rows: {node.estimated_rows ?? "unavailable"} · Startup
            cost: {node.startup_cost ?? "unavailable"} · Total cost:{" "}
            {node.total_cost ?? "unavailable"} planner units
          </span>
          {Object.entries(node.conditions).map(([key, value]) => (
            <span key={key} className="block break-words font-mono text-xs">
              {key}: {value}
            </span>
          ))}
          {node.sort_keys.length > 0 && (
            <span className="block break-words text-xs">
              Sort keys: {node.sort_keys.join(", ")}
            </span>
          )}
          {node.group_keys.length > 0 && (
            <span className="block break-words text-xs">
              Group keys: {node.group_keys.join(", ")}
            </span>
          )}
        </button>
        {node.children.length > 0 && (
          <ul className="ml-3 space-y-2">{node.children.map(render)}</ul>
        )}
      </li>
    );
  }
  return (
    <section aria-label="Estimated plan tree">
      <ul className="space-y-2">{render(root)}</ul>
    </section>
  );
}
