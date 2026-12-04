export function Spinner({ label = "Loading..." }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-sm py-2xl text-on-surface-variant">
      <span
        className="w-5 h-5 border-2 border-outline-strong border-t-primary rounded-full animate-spin"
        aria-hidden="true"
      />
      <span className="font-body text-body-md">{label}</span>
    </div>
  );
}
