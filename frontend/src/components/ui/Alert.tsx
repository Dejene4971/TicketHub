interface AlertProps {
  variant?: "error" | "success" | "warning" | "info";
  message: string;
  onDismiss?: () => void;
}

const ALERT_STYLES = {
  error: {
    box: "bg-error-container border-error/30 text-on-error-container",
    iconColor: "text-error",
    icon: "error",
  },
  success: {
    box: "bg-success-container border-success/30 text-on-success-container",
    iconColor: "text-success",
    icon: "check_circle",
  },
  warning: {
    box: "bg-warning-container border-warning/30 text-on-warning-container",
    iconColor: "text-warning",
    icon: "warning",
  },
  info: {
    box: "bg-primary-container border-primary/30 text-on-primary-container",
    iconColor: "text-primary",
    icon: "info",
  },
};

export function Alert({ variant = "error", message, onDismiss }: AlertProps) {
  const s = ALERT_STYLES[variant];
  return (
    <div
      role="alert"
      className={`border rounded px-lg py-md flex items-start justify-between gap-md ${s.box}`}
    >
      <div className="flex items-start gap-sm">
        <span
          className={`material-symbols-outlined text-[18px] mt-[2px] ${s.iconColor}`}
          aria-hidden="true"
        >
          {s.icon}
        </span>
        <span className="font-body text-body-md">{message}</span>
      </div>
      {onDismiss ? (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss alert"
          className="text-on-surface-variant hover:text-on-surface"
        >
          <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
            close
          </span>
        </button>
      ) : null}
    </div>
  );
}
