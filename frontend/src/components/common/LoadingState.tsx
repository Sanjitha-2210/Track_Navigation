import { Loader2 } from "lucide-react";

export interface LoadingStateProps {
  label?: string;
  className?: string;
}

export function LoadingState({
  label = "Loading data...",
  className = "",
}: LoadingStateProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={`flex items-center justify-center gap-2.5 rounded-xl border border-[#E2E8F0] bg-white px-4 py-6 text-sm text-[#475569] ${className}`}
    >
      <Loader2 className="h-4 w-4 animate-spin text-[#36C5F0]" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}
