import { Button } from "./Button";

interface PaginationProps {
  count: number;
  page: number;
  pageSize?: number;
  onPageChange: (nextPage: number) => void;
}

export function Pagination({
  count,
  page,
  pageSize = 20,
  onPageChange,
}: PaginationProps) {
  const totalPages = Math.max(1, Math.ceil(count / pageSize));
  if (totalPages <= 1) return null;

  return (
    <div className="flex items-center justify-between gap-md pt-sm">
      <p className="font-body text-body-sm text-on-surface-variant tabular-nums">
        Page {page} of {totalPages} ({count} total)
      </p>
      <div className="flex items-center gap-sm">
        <Button
          variant="secondary"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
        >
          Previous
        </Button>
        <Button
          variant="secondary"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
        >
          Next
        </Button>
      </div>
    </div>
  );
}
