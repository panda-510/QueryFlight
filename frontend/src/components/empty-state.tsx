import type { LucideIcon } from "lucide-react";

export function EmptyState({
  icon: Icon,
  title,
  children,
}: {
  icon: LucideIcon;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center px-6 py-12 text-center">
      <div className="mb-4 rounded-lg border bg-background p-3 text-muted-foreground">
        <Icon size={22} aria-hidden="true" />
      </div>
      <h3 className="text-sm font-semibold">{title}</h3>
      <div className="mt-2 max-w-md text-sm leading-6 text-muted-foreground">
        {children}
      </div>
    </div>
  );
}
