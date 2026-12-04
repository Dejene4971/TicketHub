import type { ReactNode } from "react";

export type BadgeVariant = "success" | "warning" | "error" | "primary" | "neutral";

const VARIANT_CLASSES: Record<BadgeVariant, { container: string; icon: string }> = {
  success: {
    container: "bg-success-container text-on-success-container",
    icon: "text-success",
  },
  warning: {
    container: "bg-warning-container text-on-warning-container",
    icon: "text-warning",
  },
  error: {
    container: "bg-error-container text-on-error-container",
    icon: "text-error",
  },
  primary: {
    container: "bg-primary-container text-on-primary-container",
    icon: "text-primary",
  },
  neutral: {
    container: "bg-surface-variant text-on-surface-variant",
    icon: "text-on-surface-variant",
  },
};

interface BadgeProps {
  variant?: BadgeVariant;
  icon?: string;
  children: ReactNode;
}

export function Badge({ variant = "neutral", icon, children }: BadgeProps) {
  const styles = VARIANT_CLASSES[variant];
  return (
    <span
      className={`inline-flex items-center gap-xs px-sm py-xs rounded-full ${styles.container}`}
    >
      {icon ? (
        <span
          className={`material-symbols-outlined text-[14px] ${styles.icon}`}
          aria-hidden="true"
        >
          {icon}
        </span>
      ) : null}
      <span className="font-label text-label-sm">{children}</span>
    </span>
  );
}

export function statusToBadge(status: string): { variant: BadgeVariant; icon: string } {
  switch (status.toUpperCase()) {
    case "APPROVED":
    case "PUBLISHED":
    case "CONFIRMED":
    case "SUCCESS":
    case "VALID":
    case "ON_SALE":
    case "ACTIVE":
      return { variant: "success", icon: "check_circle" };
    case "PENDING":
    case "INITIATED":
    case "DRAFT":
    case "UPCOMING":
      return { variant: "warning", icon: "schedule" };
    case "REJECTED":
    case "CANCELLED":
    case "FAILED":
    case "SOLD_OUT":
    case "USED":
    case "ENDED":
    case "EVENT_CANCELLED":
    case "EVENT_ENDED":
      return { variant: "error", icon: "cancel" };
    default:
      return { variant: "neutral", icon: "info" };
  }
}
