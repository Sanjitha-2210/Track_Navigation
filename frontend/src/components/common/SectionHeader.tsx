import type { ReactNode } from "react";

export interface SectionHeaderProps {
  title: string;
  subtitle?: string;
  badge?: ReactNode;
  action?: ReactNode;
  headingLevel?: "h2" | "h3";
}

export function SectionHeader({
  title,
  subtitle,
  badge,
  action,
  headingLevel = "h2",
}: SectionHeaderProps) {
  const HeadingTag = headingLevel;

  return (
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div className="space-y-0.5">
        <div className="flex flex-wrap items-center gap-2">
          <HeadingTag className="text-base font-bold tracking-tight text-[#101B2D]">
            {title}
          </HeadingTag>
          {badge}
        </div>
        {subtitle ? (
          <p className="text-xs text-[#64748B]">{subtitle}</p>
        ) : null}
      </div>
      {action ? <div className="shrink-0">{action}</div> : null}
    </div>
  );
}
