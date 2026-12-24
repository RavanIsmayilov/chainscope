export function Pager(props: {
  page: number;
  total: number;
  size: number;
  onChange: (page: number) => void;
}) {
  const { page, total, size, onChange } = props;
  if (total <= size) return null;
  return (
    <div className="pager">
      <span className="muted">
        {(page - 1) * size + 1} to {Math.min(page * size, total)} of {total}
      </span>
      <button onClick={() => onChange(page - 1)} disabled={page === 1}>
        Newer
      </button>
      <button onClick={() => onChange(page + 1)} disabled={page * size >= total}>
        Older
      </button>
    </div>
  );
}
