import type { DiffHunk } from "../api";

export function DiffView({ hunks }: { hunks: DiffHunk[] }) {
  if (!hunks.length) {
    return <p className="text-sm text-[var(--ink-soft)]">Изменений нет.</p>;
  }
  return (
    <pre className="overflow-x-auto whitespace-pre-wrap rounded-xl border border-[var(--line)] bg-white/70 p-4 font-mono text-[13px] leading-relaxed">
      {hunks.map((h, i) => {
        if (h.op === "equal") {
          return (
            <span key={i} className="text-[var(--ink-soft)]">
              {h.text}
            </span>
          );
        }
        if (h.op === "insert") {
          return (
            <span key={i} className="diff-insert">
              {h.text}
            </span>
          );
        }
        return (
          <span key={i} className="diff-delete">
            {h.text}
          </span>
        );
      })}
    </pre>
  );
}
