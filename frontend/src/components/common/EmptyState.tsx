import type { ReactNode } from "react";

export interface EmptyStateProps {
  icon: ReactNode;
  title: string;
  description: string;
  action?: ReactNode;
  className?: string;
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  className = "",
}: EmptyStateProps) {
  return (
    <div
      className={`flex flex-col items-center justify-center rounded-xl border border-dashed border-[#CBD5E1] bg-[#F8FAFC] px-6 py-10 text-center ${className}`}
    >
      <div
        className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-[#101B2D]/5 text-[#263B53]"
        aria-hidden="true"
      >
        {icon}
      </div>
      <h3 className="text-sm font-bold text-[#101B2D]">{title}</h3>
      <p className="mt-1.5 max-w-md text-xs leading-relaxed text-[#64748B]">
        {description}
      </p>
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}
