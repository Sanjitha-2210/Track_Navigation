import { useId, type InputHTMLAttributes, type ReactNode } from "react";

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  hint?: string;
  error?: string;
  leadingIcon?: ReactNode;
}

export function Input({
  label,
  hint,
  error,
  leadingIcon,
  id,
  className = "",
  ...rest
}: InputProps) {
  const generatedId = useId();
  const inputId = id ?? generatedId;
  const hintId = hint ? `${inputId}-hint` : undefined;
  const errorId = error ? `${inputId}-error` : undefined;
  const describedBy = [hintId, errorId].filter(Boolean).join(" ") || undefined;

  return (
    <div className="flex flex-col gap-1.5">
      <label
        htmlFor={inputId}
        className="text-xs font-semibold tracking-wide text-[#263B53]"
      >
        {label}
      </label>

      {hint ? (
        <p id={hintId} className="text-xs text-[#64748B]">
          {hint}
        </p>
      ) : null}

      <div className="relative flex items-center">
        {leadingIcon ? (
          <span
            className="pointer-events-none absolute left-3 text-[#64748B]"
            aria-hidden="true"
          >
            {leadingIcon}
          </span>
        ) : null}
        <input
          id={inputId}
          aria-describedby={describedBy}
          aria-invalid={error ? "true" : undefined}
          className={`min-h-[44px] w-full rounded-lg border bg-white text-sm text-[#101B2D] placeholder:text-[#94A3B8] transition-colors ${
            leadingIcon ? "pl-9 pr-3" : "px-3"
          } ${
            error
              ? "border-[#E24B4B]"
              : "border-[#CBD5E1] hover:border-[#94A3B8]"
          } disabled:bg-[#F8FAFC] disabled:text-[#64748B] disabled:cursor-not-allowed ${className}`}
          {...rest}
        />
      </div>

      {error ? (
        <p id={errorId} className="text-xs font-medium text-[#E24B4B]">
          {error}
        </p>
      ) : null}
    </div>
  );
}
