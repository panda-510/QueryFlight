import { AlertCircle, CheckCircle2, Circle } from "lucide-react";
import { cn } from "@/lib/utils";

export function Status({
  state,
  children,
}: {
  state: "ok" | "error" | "neutral";
  children: React.ReactNode;
}) {
  const Icon =
    state === "ok" ? CheckCircle2 : state === "error" ? AlertCircle : Circle;
  return (
    <span
      className={cn("inline-flex items-center gap-2 text-xs font-medium", {
        "text-success": state === "ok",
        "text-destructive": state === "error",
        "text-muted-foreground": state === "neutral",
      })}
    >
      <Icon size={14} aria-hidden="true" />
      {children}
    </span>
  );
}
