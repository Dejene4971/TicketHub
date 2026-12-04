interface KpiCardProps {
  label: string;
  value: string | number;
  sublabel?: string;
  highlighted?: boolean;
}

export function KpiCard({
  label,
  value,
  sublabel,
  highlighted = false,
}: KpiCardProps) {
  return (
    <article
      className={`bg-surface border ${
        highlighted ? "border-primary" : "border-outline"
      } rounded p-lg flex flex-col gap-xs`}
    >
      <p
        className={`font-label text-label-md ${
          highlighted ? "text-primary" : "text-on-surface-variant"
        }`}
      >
        {label}
      </p>
      <p className="font-headline text-headline-lg text-on-surface tabular-nums">
        {value}
      </p>
      {sublabel ? (
        <p className="font-body text-body-sm text-on-surface-variant">{sublabel}</p>
      ) : null}
    </article>
  );
}
