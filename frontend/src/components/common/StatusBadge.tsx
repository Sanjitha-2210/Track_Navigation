import type { ReactNode } from "react";

export type BadgeTone =
  | "success"
  | "warning"
  | "danger"
  | "info"
  | "neutral"
  | "navy";

export interface StatusBadgeProps {
  label: string;
  tone?: BadgeTone;
  dot?: boolean;
  icon?: ReactNode;
  className?: string;
}

const TONE_CLASSES: Record<BadgeTone, string> = {
  success: "bg-[#16A36A]/10 text-[#117A4F] border-[#16A36A]/25",
  warning: "bg-[#F2A93B]/15 text-[#9A610A] border-[#F2A93B]/35",
  danger: "bg-[#E24B4B]/12 text-[#B82D2D] border-[#E24B4B]/30",
  info: "bg-[#36C5F0]/15 text-[#0E6E91] border-[#36C5F0]/35",
  neutral: "bg-[#F1F5F9] text-[#475569] border-[#CBD5E1]",
  navy: "bg-[#101B2D]/8 text-[#101B2D] border-[#263B53]/20",
};

const DOT_CLASSES: Record<BadgeTone, string> = {
  success: "bg-[#16A36A]",
  warning: "bg-[#F2A93B]",
  danger: "bg-[#E24B4B]",
  info: "bg-[#36C5F0]",
  neutral: "bg-[#64748B]",
  navy: "bg-[#101B2D]",
};

export function StatusBadge({
  label,
  tone = "neutral",
  dot = false,
  icon,
  className = "",
}: StatusBadgeProps) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold leading-5 whitespace-nowrap ${TONE_CLASSES[tone]} ${className}`}
    >
      {dot ? (
        <span
          className={`h-1.5 w-1.5 rounded-full ${DOT_CLASSES[tone]}`}
          aria-hidden="true"
        />
      ) : null}
      {icon ? (
        <span className="shrink-0" aria-hidden="true">
          {icon}
        </span>
      ) : null}
      <span>{label}</span>
    </span>
  );
}
