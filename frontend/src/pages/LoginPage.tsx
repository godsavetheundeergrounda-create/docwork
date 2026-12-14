import { useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { api } from "../api";
import { isLoggedIn, setSession } from "../auth";

export function LoginPage() {
  const navigate = useNavigate();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (isLoggedIn()) {
    return <Navigate to="/" replace />;
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res =
        mode === "login"
          ? await api.login(username.trim(), password)
          : await api.register(username.trim(), password, displayName.trim());
      setSession(res.access_token, res.user);
      navigate("/", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось войти");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-5 py-10">
      <div className="animate-rise rounded-2xl border border-[var(--line)] bg-white/80 p-8 shadow-[var(--shadow)]">
        <p className="brand text-3xl font-bold text-[var(--ink)]">DocWork</p>
        <p className="mt-2 text-sm text-[var(--ink-soft)]">
          Вход для сотрудников компании. Документы видны только своему аккаунту.
        </p>

        <div className="mt-6 flex gap-2 text-sm">
          <button
            type="button"
            className={`rounded-lg px-3 py-1.5 ${mode === "login" ? "bg-[var(--ink)] text-white" : "text-[var(--ink-soft)]"}`}
            onClick={() => setMode("login")}
          >
            Вход
          </button>
          <button
            type="button"
            className={`rounded-lg px-3 py-1.5 ${mode === "register" ? "bg-[var(--ink)] text-white" : "text-[var(--ink-soft)]"}`}
            onClick={() => setMode("register")}
          >
            Регистрация
          </button>
        </div>

        <form className="mt-5 space-y-3" onSubmit={(e) => void onSubmit(e)}>
          {mode === "register" && (
            <input
              className="w-full rounded-xl border border-[var(--line)] bg-white px-4 py-3 text-sm outline-none focus:border-[var(--accent)]"
              placeholder="Имя"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
            />
          )}
          <input
            className="w-full rounded-xl border border-[var(--line)] bg-white px-4 py-3 text-sm outline-none focus:border-[var(--accent)]"
            placeholder="Логин"
            autoComplete="username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
          />
          <input
            type="password"
            className="w-full rounded-xl border border-[var(--line)] bg-white px-4 py-3 text-sm outline-none focus:border-[var(--accent)]"
            placeholder="Пароль"
            autoComplete={mode === "login" ? "current-password" : "new-password"}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            minLength={mode === "register" ? 6 : 1}
          />
          {error && (
            <div className="rounded-lg bg-[rgba(163,59,45,0.08)] px-3 py-2 text-sm text-[var(--danger)]">
              {error}
            </div>
          )}
          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-xl bg-[var(--accent)] px-4 py-3 text-sm font-semibold text-white hover:brightness-110 disabled:opacity-60"
          >
            {busy ? "…" : mode === "login" ? "Войти" : "Создать аккаунт"}
          </button>
        </form>

        <p className="mt-4 text-xs text-[var(--ink-soft)]">
          Демо-админ по умолчанию: <code>admin</code> / <code>admin123</code>
        </p>
      </div>
    </div>
  );
}
