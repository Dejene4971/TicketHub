import type { ButtonHTMLAttributes, ReactNode } from "react";

type ButtonVariant = "primary" | "secondary" | "danger" | "ghost";

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "bg-primary text-on-primary hover:bg-primary-hover disabled:opacity-50",
  secondary:
    "bg-surface text-on-surface border border-outline-strong hover:bg-surface-variant disabled:opacity-50",
  danger:
    "bg-error text-on-error hover:opacity-90 disabled:opacity-50",
  ghost:
    "bg-transparent text-on-surface-variant hover:bg-surface-variant hover:text-on-surface disabled:opacity-50",
};

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  icon?: string;
  loading?: boolean;
  children: ReactNode;
}

export function Button({
  variant = "primary",
  icon,
  loading = false,
  disabled,
  className = "",
  type = "button",
  children,
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      disabled={Boolean(disabled || loading)}
      className={`inline-flex items-center justify-center gap-xs min-h-touch-target px-lg py-sm rounded font-label text-label-lg transition-colors duration-state-change cursor-pointer disabled:cursor-not-allowed ${VARIANT_CLASSES[variant]} ${className}`}
      {...rest}
    >
      {loading ? (
        <span
          className="material-symbols-outlined text-[18px] animate-spin"
          aria-hidden="true"
        >
          progress_activity
        </span>
      ) : icon ? (
        <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
          {icon}
        </span>
      ) : null}
      {children}
    </button>
  );
}
