import { clsx } from "clsx";
import type { ReactNode } from "react";

export function Panel({
  title,
  right,
  children,
  className,
}: {
  title?: string;
  right?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section
      className={clsx(
        "rounded-lg border border-forge-border bg-forge-panel",
        className,
      )}
    >
      {title && (
        <header className="flex items-center justify-between border-b border-forge-border px-4 py-2.5">
          <h2 className="text-sm font-medium text-gray-200">{title}</h2>
          {right}
        </header>
      )}
      <div className="p-4">{children}</div>
    </section>
  );
}

/** Placeholder used for heavy viewers wired up in later milestones. */
export function ComingSoon({ what, milestone }: { what: string; milestone: string }) {
  return (
    <div className="flex h-full min-h-[200px] flex-col items-center justify-center rounded-md border border-dashed border-forge-border text-center text-sm text-gray-500">
      <div className="font-medium text-gray-400">{what}</div>
      <div className="mt-1 text-xs">Integration lands in {milestone}</div>
    </div>
  );
}
