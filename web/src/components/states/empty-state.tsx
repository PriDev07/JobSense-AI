import type { LucideIcon } from "lucide-react";

export function EmptyState({
  icon: Icon,
  title,
  children,
}: {
  icon: LucideIcon;
  title: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center rounded-xl border border-dashed px-6 py-16 text-center">
      <Icon aria-hidden className="text-muted-foreground mb-4 size-6" />
      <h2 className="font-medium">{title}</h2>
      {children && <div className="text-muted-foreground mt-2 max-w-md text-sm">{children}</div>}
    </div>
  );
}
