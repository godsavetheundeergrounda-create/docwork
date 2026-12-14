const styles: Record<string, string> = {
  ready: "bg-[rgba(31,111,91,0.12)] text-[var(--accent)]",
  pending: "bg-[rgba(154,107,18,0.12)] text-[var(--warn)]",
  processing: "bg-[rgba(154,107,18,0.12)] text-[var(--warn)]",
  failed: "bg-[rgba(163,59,45,0.12)] text-[var(--danger)]",
  found: "bg-[rgba(31,111,91,0.12)] text-[var(--accent)]",
  missing: "bg-[rgba(19,32,25,0.06)] text-[var(--ink-soft)]",
  ambiguous: "bg-[rgba(154,107,18,0.12)] text-[var(--warn)]",
};

const labels: Record<string, string> = {
  ready: "Готово",
  pending: "В очереди",
  processing: "Обработка",
  failed: "Ошибка",
  found: "Найдено",
  missing: "Не найдено",
  ambiguous: "Неоднозначно",
};

export function StatusBadge({ status }: { status: string }) {
  const cls = styles[status] || styles.missing;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-xs font-medium ${cls}`}
    >
      {(status === "processing" || status === "pending") && (
        <span className="status-dot h-1.5 w-1.5 rounded-full bg-current" />
      )}
      {labels[status] || status}
    </span>
  );
}
