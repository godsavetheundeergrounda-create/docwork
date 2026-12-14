import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Download,
  MessageSquare,
  PencilLine,
  GitCompare,
  Tags,
  FileText,
  Trash2,
} from "lucide-react";
import {
  api,
  type Attribute,
  type ChatMessage,
  type CompareResult,
  type DocumentDetail,
  type EditProposal,
  type Version,
} from "../api";
import { StatusBadge } from "../components/StatusBadge";
import { DiffView } from "../components/DiffView";

type Tab = "text" | "chat" | "attributes" | "edit" | "compare" | "versions";

export function DocumentPage() {
  const { id = "" } = useParams();
  const [doc, setDoc] = useState<DocumentDetail | null>(null);
  const [versionId, setVersionId] = useState<string>("");
  const [tab, setTab] = useState<Tab>("text");
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const d = await api.getDocument(id);
      setDoc(d);
      setVersionId((prev) => {
        if (prev && d.versions.some((v) => v.id === prev)) return prev;
        return d.versions[d.versions.length - 1]?.id || "";
      });
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка загрузки");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void load();
    const t = setInterval(() => void load(), 3000);
    return () => clearInterval(t);
  }, [load]);

  const version = useMemo(
    () => doc?.versions.find((v) => v.id === versionId) || null,
    [doc, versionId],
  );

  useEffect(() => {
    if (!doc || !versionId) return;
    void api
      .versionText(doc.id, versionId)
      .then((r) => setText(r.plain_text || ""))
      .catch(() => setText(""));
  }, [doc, versionId]);

  async function removeDoc() {
    if (!doc || !confirm("Удалить документ и все версии?")) return;
    await api.deleteDocument(doc.id);
    window.location.href = "/";
  }

  if (loading) {
    return <p className="p-10 text-sm text-[var(--ink-soft)]">Загрузка документа…</p>;
  }
  if (!doc) {
    return (
      <div className="p-10">
        <p className="text-[var(--danger)]">{error || "Документ не найден"}</p>
        <Link to="/" className="mt-4 inline-block text-sm text-[var(--accent)]">
          На главную
        </Link>
      </div>
    );
  }

  const tabs: { id: Tab; label: string; icon: typeof FileText }[] = [
    { id: "text", label: "Текст", icon: FileText },
    { id: "chat", label: "Вопросы", icon: MessageSquare },
    { id: "attributes", label: "Атрибуты", icon: Tags },
    { id: "edit", label: "Правка", icon: PencilLine },
    { id: "compare", label: "Сравнение", icon: GitCompare },
    { id: "versions", label: "Версии", icon: Download },
  ];

  return (
    <div className="mx-auto min-h-screen max-w-6xl px-5 pb-20 pt-6 md:px-8">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/"
          className="inline-flex items-center gap-2 text-sm text-[var(--ink-soft)] hover:text-[var(--ink)]"
        >
          <ArrowLeft size={16} /> Все документы
        </Link>
        <button
          type="button"
          onClick={() => void removeDoc()}
          className="inline-flex items-center gap-2 text-xs text-[var(--danger)] opacity-80 hover:opacity-100"
        >
          <Trash2 size={14} /> Удалить
        </button>
      </div>

      <header className="animate-rise mb-8">
        <p className="brand text-3xl font-bold tracking-tight md:text-4xl">{doc.title}</p>
        <div className="mt-2 flex flex-wrap items-center gap-2 text-sm text-[var(--ink-soft)]">
          <span className="uppercase">{doc.format}</span>
          <span>·</span>
          <span>{doc.original_filename}</span>
          {version && <StatusBadge status={version.status} />}
          {version?.status_message && <span className="text-xs">— {version.status_message}</span>}
        </div>
      </header>

      <div className="mb-6 flex flex-wrap items-center gap-3">
        <label className="text-xs font-medium uppercase tracking-wide text-[var(--ink-soft)]">
          Версия
        </label>
        <select
          className="rounded-lg border border-[var(--line)] bg-white/80 px-3 py-2 text-sm outline-none focus:border-[var(--accent)]"
          value={versionId}
          onChange={(e) => setVersionId(e.target.value)}
        >
          {doc.versions.map((v) => (
            <option key={v.id} value={v.id}>
              v{v.version_number} ({v.status})
            </option>
          ))}
        </select>
        {version && (
          <a
            href={api.downloadUrl(doc.id, version.id)}
            className="inline-flex items-center gap-2 rounded-lg border border-[var(--line)] bg-white/70 px-3 py-2 text-sm hover:border-[var(--accent)]"
          >
            <Download size={14} /> Скачать
          </a>
        )}
      </div>

      <nav className="mb-6 flex gap-1 overflow-x-auto border-b border-[var(--line)] pb-px">
        {tabs.map((t) => {
          const Icon = t.icon;
          const active = tab === t.id;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`inline-flex shrink-0 items-center gap-2 border-b-2 px-3 py-2.5 text-sm transition ${
                active
                  ? "border-[var(--accent)] font-semibold text-[var(--ink)]"
                  : "border-transparent text-[var(--ink-soft)] hover:text-[var(--ink)]"
              }`}
            >
              <Icon size={15} />
              {t.label}
            </button>
          );
        })}
      </nav>

      {error && (
        <div className="mb-4 rounded-xl bg-[rgba(163,59,45,0.08)] px-4 py-3 text-sm text-[var(--danger)]">
          {error}
        </div>
      )}

      <div className="animate-rise">
        {tab === "text" && <TextPanel text={text} version={version} />}
        {tab === "chat" && version && (
          <ChatPanel documentId={doc.id} version={version} onError={setError} />
        )}
        {tab === "attributes" && version && (
          <AttributesPanel documentId={doc.id} version={version} />
        )}
        {tab === "edit" && version && (
          <EditPanel
            documentId={doc.id}
            version={version}
            onApplied={() => void load()}
            onError={setError}
          />
        )}
        {tab === "compare" && (
          <ComparePanel documentId={doc.id} versions={doc.versions} onError={setError} />
        )}
        {tab === "versions" && <VersionsPanel documentId={doc.id} versions={doc.versions} />}
      </div>
    </div>
  );
}

function TextPanel({ text, version }: { text: string; version: Version | null }) {
  if (!version) return null;
  if (version.status !== "ready" && !text) {
    return (
      <div className="rounded-2xl border border-[var(--line)] bg-white/60 px-5 py-10 text-center text-sm text-[var(--ink-soft)]">
        Идёт обработка документа…
      </div>
    );
  }
  return (
    <article className="rounded-2xl border border-[var(--line)] bg-white/75 p-5 shadow-[var(--shadow)] md:p-8">
      <pre className="whitespace-pre-wrap font-[var(--font-body)] text-[15px] leading-7 text-[var(--ink)]">
        {text || "Текст ещё не извлечён."}
      </pre>
    </article>
  );
}

function ChatPanel({
  documentId,
  version,
  onError,
}: {
  documentId: string;
  version: Version;
  onError: (e: string | null) => void;
}) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    void api
      .chatHistory(documentId, version.id)
      .then(setMessages)
      .catch((e) => onError(e.message));
  }, [documentId, version.id, onError]);

  async function send() {
    if (!question.trim() || busy) return;
    if (version.status !== "ready") {
      onError("Дождитесь готовности версии");
      return;
    }
    setBusy(true);
    onError(null);
    const q = question.trim();
    setQuestion("");
    setMessages((m) => [
      ...m,
      {
        id: `tmp-${Date.now()}`,
        role: "user",
        content: q,
        citations: [],
        created_at: new Date().toISOString(),
      },
    ]);
    try {
      const ans = await api.ask(documentId, version.id, q);
      setMessages((m) => [
        ...m,
        {
          id: `ans-${Date.now()}`,
          role: "assistant",
          content: ans.answer,
          citations: ans.citations,
          created_at: new Date().toISOString(),
        },
      ]);
    } catch (e) {
      onError(e instanceof Error ? e.message : "Ошибка ответа");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid gap-4">
      <div className="min-h-[280px] space-y-3 rounded-2xl border border-[var(--line)] bg-white/70 p-4 md:p-5">
        {messages.length === 0 && (
          <p className="text-sm text-[var(--ink-soft)]">
            Спросите о содержании этой версии. Ответ придёт со ссылками на страницы/разделы.
          </p>
        )}
        {messages.map((m) => (
          <div
            key={m.id}
            className={`max-w-[90%] rounded-xl px-4 py-3 text-sm leading-relaxed ${
              m.role === "user"
                ? "ml-auto bg-[var(--ink)] text-[var(--paper)]"
                : "bg-[var(--paper-deep)] text-[var(--ink)]"
            }`}
          >
            <div>{m.content}</div>
            {m.citations?.length > 0 && (
              <ul className="mt-3 space-y-2 border-t border-black/10 pt-3">
                {m.citations.map((c, i) => (
                  <li key={i} className="text-xs opacity-90">
                    <span className="font-semibold text-[var(--accent)]">{c.locator}</span>
                    <span className="mt-0.5 block text-[var(--ink-soft)]">{c.snippet}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        ))}
      </div>
      <div className="flex flex-col gap-2 sm:flex-row">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && void send()}
          placeholder="Например: кто утвердил документ и когда?"
          className="flex-1 rounded-xl border border-[var(--line)] bg-white px-4 py-3 text-sm outline-none focus:border-[var(--accent)]"
        />
        <button
          type="button"
          disabled={busy}
          onClick={() => void send()}
          className="rounded-xl bg-[var(--accent)] px-5 py-3 text-sm font-semibold text-white hover:brightness-110 disabled:opacity-60"
        >
          {busy ? "Думаю…" : "Спросить"}
        </button>
      </div>
    </div>
  );
}

function AttributesPanel({ documentId, version }: { documentId: string; version: Version }) {
  const [attrs, setAttrs] = useState<Attribute[]>(version.attributes || []);

  useEffect(() => {
    void api.attributes(documentId, version.id).then(setAttrs).catch(() => setAttrs(version.attributes || []));
  }, [documentId, version]);

  if (version.status !== "ready") {
    return (
      <p className="text-sm text-[var(--ink-soft)]">Атрибуты появятся после обработки версии.</p>
    );
  }

  if (!attrs.length) {
    return <p className="text-sm text-[var(--ink-soft)]">Атрибуты не извлечены.</p>;
  }

  return (
    <div className="grid gap-3 md:grid-cols-2">
      {attrs.map((a) => (
        <div
          key={a.id || a.key}
          className="rounded-2xl border border-[var(--line)] bg-white/75 p-4 shadow-[var(--shadow)]"
        >
          <div className="mb-2 flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold">{a.label}</h3>
            <StatusBadge status={a.status} />
          </div>
          <p className="text-sm leading-relaxed text-[var(--ink)]">
            {a.value || "—"}
          </p>
          {a.normalized_date && (
            <p className="mt-2 text-xs text-[var(--accent)]">Норм. дата: {a.normalized_date}</p>
          )}
          {a.source_fragment && (
            <blockquote className="mt-3 border-l-2 border-[var(--accent)] pl-3 text-xs text-[var(--ink-soft)]">
              {a.source_locator && (
                <span className="mb-1 block font-medium text-[var(--accent)]">{a.source_locator}</span>
              )}
              {a.source_fragment}
            </blockquote>
          )}
        </div>
      ))}
    </div>
  );
}

function EditPanel({
  documentId,
  version,
  onApplied,
  onError,
}: {
  documentId: string;
  version: Version;
  onApplied: () => void;
  onError: (e: string | null) => void;
}) {
  const [request, setRequest] = useState("");
  const [proposal, setProposal] = useState<EditProposal | null>(null);
  const [busy, setBusy] = useState(false);

  async function propose() {
    if (!request.trim()) return;
    setBusy(true);
    onError(null);
    try {
      const p = await api.proposeEdit(documentId, version.id, request.trim());
      setProposal(p);
    } catch (e) {
      onError(e instanceof Error ? e.message : "Не удалось подготовить правку");
    } finally {
      setBusy(false);
    }
  }

  async function confirm(accept: boolean) {
    if (!proposal) return;
    setBusy(true);
    try {
      await api.confirmEdit(documentId, proposal.id, accept);
      setProposal(null);
      setRequest("");
      onApplied();
    } catch (e) {
      onError(e instanceof Error ? e.message : "Ошибка подтверждения");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <p className="text-sm text-[var(--ink-soft)]">
        Опишите правку обычным языком. Сначала покажем diff, новая версия сохранится только после
        подтверждения.
      </p>
      <textarea
        value={request}
        onChange={(e) => setRequest(e.target.value)}
        rows={4}
        placeholder='Например: добавь в конец абзац «Ответственный — отдел качества»'
        className="w-full rounded-xl border border-[var(--line)] bg-white px-4 py-3 text-sm outline-none focus:border-[var(--accent)]"
      />
      <button
        type="button"
        disabled={busy || version.status !== "ready"}
        onClick={() => void propose()}
        className="rounded-xl bg-[var(--ink)] px-5 py-3 text-sm font-semibold text-[var(--paper)] hover:opacity-90 disabled:opacity-50"
      >
        {busy ? "Готовлю…" : "Показать diff"}
      </button>

      {proposal && (
        <div className="space-y-3 rounded-2xl border border-[var(--line)] bg-white/80 p-4">
          <h3 className="text-sm font-semibold">Предпросмотр изменений</h3>
          <DiffView hunks={proposal.diff} />
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => void confirm(true)}
              className="rounded-xl bg-[var(--accent)] px-4 py-2 text-sm font-semibold text-white"
            >
              Подтвердить и сохранить версию
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void confirm(false)}
              className="rounded-xl border border-[var(--line)] px-4 py-2 text-sm"
            >
              Отклонить
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

function ComparePanel({
  documentId,
  versions,
  onError,
}: {
  documentId: string;
  versions: Version[];
  onError: (e: string | null) => void;
}) {
  const sorted = [...versions].sort((a, b) => a.version_number - b.version_number);
  const [a, setA] = useState(sorted[0]?.id || "");
  const [b, setB] = useState(sorted[sorted.length - 1]?.id || "");
  const [result, setResult] = useState<CompareResult | null>(null);
  const [busy, setBusy] = useState(false);

  async function run() {
    setBusy(true);
    onError(null);
    try {
      setResult(await api.compare(documentId, a, b));
    } catch (e) {
      onError(e instanceof Error ? e.message : "Ошибка сравнения");
    } finally {
      setBusy(false);
    }
  }

  if (sorted.length < 2) {
    return (
      <p className="text-sm text-[var(--ink-soft)]">
        Для сравнения нужно минимум две версии. Сделайте правку, чтобы появилась v2.
      </p>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3">
        <label className="text-sm">
          <span className="mb-1 block text-xs text-[var(--ink-soft)]">Старая</span>
          <select
            className="rounded-lg border border-[var(--line)] bg-white px-3 py-2 text-sm"
            value={a}
            onChange={(e) => setA(e.target.value)}
          >
            {sorted.map((v) => (
              <option key={v.id} value={v.id}>
                v{v.version_number}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm">
          <span className="mb-1 block text-xs text-[var(--ink-soft)]">Новая</span>
          <select
            className="rounded-lg border border-[var(--line)] bg-white px-3 py-2 text-sm"
            value={b}
            onChange={(e) => setB(e.target.value)}
          >
            {sorted.map((v) => (
              <option key={v.id} value={v.id}>
                v{v.version_number}
              </option>
            ))}
          </select>
        </label>
        <button
          type="button"
          disabled={busy}
          onClick={() => void run()}
          className="rounded-xl bg-[var(--accent)] px-4 py-2 text-sm font-semibold text-white"
        >
          {busy ? "Сравниваю…" : "Сравнить"}
        </button>
      </div>

      {result && (
        <div className="space-y-5">
          <div>
            <h3 className="mb-2 text-sm font-semibold">Текст (git-like)</h3>
            <DiffView hunks={result.text_diff} />
          </div>
          <div>
            <h3 className="mb-2 text-sm font-semibold">Атрибуты</h3>
            <div className="space-y-2">
              {result.attribute_diffs.map((d) => (
                <div
                  key={d.key}
                  className={`rounded-xl border px-4 py-3 text-sm ${
                    d.changed
                      ? "border-[rgba(31,111,91,0.35)] bg-[rgba(47,154,125,0.08)]"
                      : "border-[var(--line)] bg-white/60"
                  }`}
                >
                  <div className="mb-1 font-medium">
                    {d.label} {d.changed ? "· изменено" : "· без изменений"}
                  </div>
                  <div className="grid gap-2 md:grid-cols-2">
                    <div>
                      <div className="text-xs text-[var(--ink-soft)]">Было</div>
                      <div>{d.old_value || "—"}</div>
                      {d.old_normalized_date && (
                        <div className="text-xs text-[var(--accent)]">{d.old_normalized_date}</div>
                      )}
                      {d.old_source_locator && (
                        <div className="text-xs text-[var(--ink-soft)]">{d.old_source_locator}</div>
                      )}
                    </div>
                    <div>
                      <div className="text-xs text-[var(--ink-soft)]">Стало</div>
                      <div>{d.new_value || "—"}</div>
                      {d.new_normalized_date && (
                        <div className="text-xs text-[var(--accent)]">{d.new_normalized_date}</div>
                      )}
                      {d.new_source_locator && (
                        <div className="text-xs text-[var(--ink-soft)]">{d.new_source_locator}</div>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function VersionsPanel({ documentId, versions }: { documentId: string; versions: Version[] }) {
  const sorted = [...versions].sort((a, b) => b.version_number - a.version_number);
  return (
    <ul className="space-y-3">
      {sorted.map((v) => (
        <li
          key={v.id}
          className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[var(--line)] bg-white/70 px-4 py-3"
        >
          <div>
            <div className="font-semibold">Версия {v.version_number}</div>
            <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-[var(--ink-soft)]">
              <StatusBadge status={v.status} />
              <span>{new Date(v.created_at).toLocaleString("ru-RU")}</span>
              {v.edit_request && <span>· правка: {v.edit_request}</span>}
            </div>
          </div>
          <a
            href={api.downloadUrl(documentId, v.id)}
            className="inline-flex items-center gap-2 rounded-lg border border-[var(--line)] px-3 py-2 text-sm hover:border-[var(--accent)]"
          >
            <Download size={14} /> Скачать
          </a>
        </li>
      ))}
    </ul>
  );
}
