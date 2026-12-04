import type { ReactNode } from "react";

interface EmptyStateProps {
  icon: string;
  title: string;
  description: string;
  action?: ReactNode;
}

export function EmptyState({ icon, title, description, action }: EmptyStateProps) {
  return (
    <div className="bg-surface border border-outline rounded p-2xl flex flex-col items-center text-center gap-md">
      <span
        className="inline-flex items-center justify-center w-[48px] h-[48px] rounded-full bg-surface-variant text-on-surface-variant"
        aria-hidden="true"
      >
        <span className="material-symbols-outlined text-[24px]">{icon}</span>
      </span>
      <div className="flex flex-col gap-xs max-w-md">
        <h3 className="font-title text-title-md text-on-surface">{title}</h3>
        <p className="font-body text-body-md text-on-surface-variant">{description}</p>
      </div>
      {action}
    </div>
  );
}
