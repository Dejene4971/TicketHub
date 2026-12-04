import type { ReactNode } from "react";

interface ModalProps {
  open: boolean;
  title: string;
  onClose: () => void;
  children: ReactNode;
  footer?: ReactNode;
  maxWidthClass?: string;
}

export function Modal({
  open,
  title,
  onClose,
  children,
  footer,
  maxWidthClass = "max-w-md",
}: ModalProps) {
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-lg"
      role="dialog"
      aria-modal="true"
      aria-label={title}
    >
      <div
        className={`w-full ${maxWidthClass} rounded bg-surface border border-outline text-on-surface shadow-lg overflow-hidden`}
      >
        <header className="px-xl py-lg border-b border-outline flex items-center justify-between">
          <h2 className="font-title text-title-lg text-on-surface">{title}</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close dialog"
            className="inline-flex items-center justify-center min-h-touch-target w-[44px] rounded text-on-surface-variant hover:bg-surface-variant"
          >
            <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
              close
            </span>
          </button>
        </header>
        <div className="p-xl flex flex-col gap-md max-h-[75vh] overflow-y-auto">
          {children}
        </div>
        {footer ? (
          <footer className="px-xl py-lg border-t border-outline bg-background flex justify-end gap-md">
            {footer}
          </footer>
        ) : null}
      </div>
    </div>
  );
}
