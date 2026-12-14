import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { FileUp, Files, ArrowRight } from "lucide-react";
import { api, type DocumentSummary, type Me } from "../api";
import { clearSession } from "../auth";
import { StatusBadge } from "../components/StatusBadge";

export function HomePage() {
  const navigate = useNavigate();
  const [docs, setDocs] = useState<DocumentSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [llmMode, setLlmMode] = useState<string>("");
  const [me, setMe] = useState<Me | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const load = useCallback(async () => {
    try {
      const [list, health, viewer] = await Promise.all([
        api.listDocuments(),
        api.health(),
        api.me(),
      ]);
      setDocs(list);
      setLlmMode(health.llm_mode);
      setMe(viewer);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Не удалось загрузить список");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
    const t = setInterval(() => void load(), 4000);
    return () => clearInterval(t);
  }, [load]);

  async function onUpload(file: File | null) {
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      await api.upload(file);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка загрузки");
    } finally {
      setUploading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  return (
    <div className="mx-auto min-h-screen max-w-6xl px-5 pb-16 pt-8 md:px-8">
      <header className="animate-rise mb-12 flex flex-wrap items-end justify-between gap-6">
        <div>
          <p className="brand mb-2 text-4xl font-bold tracking-tight text-[var(--ink)] md:text-5xl">
            DocWork
          </p>
          <p className="max-w-xl text-[15px] leading-relaxed text-[var(--ink-soft)]">
            Загружайте PDF и DOCX, задавайте вопросы с цитатами, правьте по запросу и
            сравнивайте версии — без OCR, только документы с текстовым слоем.
          </p>
        </div>
        <div className="text-right text-xs text-[var(--ink-soft)]">
          <div>{me ? me.name : "…"}</div>
          <div className="mt-1">
            LLM: {llmMode || "…"}
            {llmMode === "Live -> Mock" ? " (API недоступен)" : ""}
          </div>
          <button
            type="button"
            className="mt-2 text-[var(--accent)] hover:underline"
            onClick={() => {
              clearSession();
              navigate("/login");
            }}
          >
            Выйти
          </button>
        </div>
      </header>

      <section className="animate-rise-delay mb-10 overflow-hidden rounded-2xl border border-[var(--line)] bg-[var(--ink)] text-[var(--paper)] shadow-[var(--shadow)]">
        <div
          className="relative px-6 py-10 md:px-10"
          style={{
            backgroundImage:
              "linear-gradient(120deg, rgba(47,154,125,0.25), transparent 40%), linear-gradient(0deg, rgba(255,255,255,0.04), transparent)",
          }}
        >
          <h2 className="brand mb-3 text-2xl font-semibold md:text-3xl">Новый документ</h2>
          <p className="mb-6 max-w-lg text-sm text-[var(--paper)]/75">
            Файл станет первой версией. Индексация и извлечение атрибутов идут асинхронно.
          </p>
          <label className="inline-flex cursor-pointer items-center gap-3 rounded-xl bg-[var(--accent-bright)] px-5 py-3 text-sm font-semibold text-white transition hover:brightness-110">
            <FileUp size={18} />
            {uploading ? "Загрузка…" : "Выбрать PDF или DOCX"}
            <input
              ref={inputRef}
              type="file"
              accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              className="hidden"
              disabled={uploading}
              onChange={(e) => void onUpload(e.target.files?.[0] || null)}
            />
          </label>
        </div>
      </section>

      {error && (
        <div className="mb-6 rounded-xl border border-[rgba(163,59,45,0.25)] bg-[rgba(163,59,45,0.08)] px-4 py-3 text-sm text-[var(--danger)]">
          {error}
        </div>
      )}

      <section>
        <div className="mb-4 flex items-center gap-2 text-sm font-medium text-[var(--ink-soft)]">
          <Files size={16} />
          Ваши документы
        </div>

        {loading ? (
          <p className="text-sm text-[var(--ink-soft)]">Загрузка…</p>
        ) : docs.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-[var(--line)] bg-white/50 px-6 py-14 text-center">
            <p className="brand text-xl text-[var(--ink)]">Пока пусто</p>
            <p className="mt-2 text-sm text-[var(--ink-soft)]">
              Загрузите первый файл, чтобы открыть чат, атрибуты и сравнение версий.
            </p>
          </div>
        ) : (
          <ul className="space-y-3">
            {docs.map((d, idx) => (
              <li
                key={d.id}
                className="animate-rise group rounded-2xl border border-[var(--line)] bg-white/70 px-5 py-4 shadow-[var(--shadow)] transition hover:border-[rgba(31,111,91,0.35)] hover:bg-white"
                style={{ animationDelay: `${idx * 0.04}s` }}
              >
                <Link to={`/documents/${d.id}`} className="flex items-center justify-between gap-4">
                  <div className="min-w-0">
                    <div className="truncate text-base font-semibold text-[var(--ink)]">
                      {d.title}
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-[var(--ink-soft)]">
                      <span className="uppercase tracking-wide">{d.format}</span>
                      <span>·</span>
                      <span>{d.original_filename}</span>
                      <span>·</span>
                      <span>v{d.latest_version ?? "—"}</span>
                      {d.latest_status && <StatusBadge status={d.latest_status} />}
                    </div>
                  </div>
                  <ArrowRight
                    className="shrink-0 text-[var(--ink-soft)] transition group-hover:translate-x-1 group-hover:text-[var(--accent)]"
                    size={18}
                  />
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
