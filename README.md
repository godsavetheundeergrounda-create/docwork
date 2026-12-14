# DocWork — сервис работы с документами

MVP для загрузки **PDF** (с текстовым слоем) и **DOCX**, вопросов по версии с цитатами, правок по текстовому запросу, извлечения атрибутов и сравнения версий.

Сканы / OCR **не** входят в первую версию.

## Возможности

| Функция | Что делает |
|---|---|
| Загрузка | Парсинг текста и структуры, индексация, статус обработки; файл = v1 |
| Q&A | Свободный вопрос по версии + ссылки на стр./разделы; честный отказ при нехватке данных |
| Правки | Diff-предпросмотр → подтверждение → новая версия в исходном формате |
| Атрибуты | Процесс, назначение, ответственные, даты (+ нормализация) с фрагментом-источником |
| Сравнение | Git-like diff текста и дельта атрибутов между двумя версиями |

## Архитектура субагентов

Оркестратор держит только **ID документа/версии и тип задачи**. Полный текст не таскается по всему пайплайну.

```
upload → ParserAgent → IndexerAgent → AttributesAgent
                ↘ Qdrant (по document_id + version_id)

ask     → QAAgent        (top-k фрагменты)
edit    → EditorAgent    (текст одной версии + запрос)
compare → DiffAgent      (два plain_text + атрибуты)
```

MCP-инструменты (`search_fragments`, `read_version`, `prepare_edit`) вызывают те же сервисы через `/api/mcp`.

**Стек:** FastAPI · Pydantic · LangGraph · **Docling** (основной парсер) · Qdrant · SQLAlchemy + **PostgreSQL** · React + Vite + Tailwind · **логин/пароль (JWT)** для сотрудников компании, документы по владельцу, rate limits.

LLM по умолчанию в mock-режиме (без API-ключа). Деплой — на свой сервер / Docker; Cursor для входа не нужен.

## Структура репозитория

Раскладка по папкам сервисов: одна папка — одна роль. Сам процесс не меняется: UI и API по-прежнему поднимаются локально, без обязательной сборки всех образов.

```
docwork/
├── docs/                 документация и отчёты по ТЗ
├── frontend/             UI (React + Vite) + docker/Dockerfile
├── backend/              FastAPI, JWT, версии, очередь фоновых задач + docker/Dockerfile
├── llm/                  субагенты LangGraph и оркестратор
├── models/               клиент LLM и embeddings
├── mcp/                  MCP-инструменты и парсинг Docling
├── postgres/docker/      образ PostgreSQL
├── qdrant/docker/        образ Qdrant
├── libs/contracts/       общие Pydantic-схемы API
├── compose.yaml          Postgres и Qdrant
├── docker-compose.yml    тот же compose (совместимость)
├── .env.example          шаблон .env
├── scripts/              демо-документ и запуск
├── tests/                smoke-тест API
├── data/                 uploads, versions, локальный Qdrant, samples
└── README.md
```

## Быстрый старт

### 0. PostgreSQL

Нужен запущенный Postgres (по умолчанию `DATABASE_URL` смотрит на `localhost:5432`).

```bash
docker compose up -d postgres
```

Если Compose пишет `project name must not be empty` (часто из‑за кириллицы в пути папки), запускайте так:

```bash
docker compose -p docwork up -d postgres
```

Учётные данные по умолчанию: пользователь/пароль/БД = `docwork` / `docwork` / `docwork`.  
На Windows нужен [Docker Desktop](https://www.docker.com/products/docker-desktop/).

Скопируйте `.env.example` → `backend/.env` (при необходимости поправьте `DATABASE_URL`).

### 1. Backend

```bash
cd backend
uv sync
uv run uvicorn app.main:app --host 0.0.0.0 --port 8765
```

`uv sync` ставит в том числе **Docling** и драйвер Postgres (`asyncpg`).

Вход: страница `/login`. Стартовый админ: `admin` / `admin123` (смените через `ADMIN_PASSWORD`). Можно регистрировать сотрудников (`ALLOW_SELF_REGISTER=true`).

По умолчанию LLM в **mock-режиме**. Для живой модели:

```bash
export USE_MOCK_LLM=false
export LLM_API_KEY=sk-...
# опционально LLM_BASE_URL / LLM_MODEL
```

### 2. Frontend (dev)

```bash
cd frontend
npm install
npm run dev    # http://127.0.0.1:5174 — проксирует /api на backend :8765
```

### 3. Production-like (один порт)

```bash
cd frontend && npm run build   # сборка в frontend/dist
cd ../backend && uv run uvicorn app.main:app --host 0.0.0.0 --port 8765
```

Откройте http://127.0.0.1:8765 — UI и API на одном порту.

### Демо-документ

```bash
uv run --directory backend python ../scripts/make_sample_docx.py
uv run --directory backend python ../tests/ops/smoke_test.py
```

Затем загрузите `data/samples/reglament.docx` через UI.

## Docker-сервисы

```bash
# только БД (минимум)
docker compose up -d postgres

# БД + Qdrant
docker compose up -d
export QDRANT_URL=http://localhost:6333
```

`DATABASE_URL` по умолчанию уже указывает на compose-Postgres. SQLite оставлен только как аварийный override.

## API (кратко)

- `POST /api/documents` — загрузка
- `GET /api/documents/{id}` — документ и версии
- `POST /api/documents/{id}/chat` — вопрос по версии
- `POST /api/documents/{id}/edits` → `.../confirm` — правка
- `POST /api/documents/{id}/compare` — сравнение
- `GET /api/mcp/tools` — список MCP-инструментов

## Экономия контекста

1. Поиск ограничен **одной версией** одного документа.
2. В LLM уходят только **top-k** сниппеты (~450 символов), не весь файл.
3. Субагенты изолированы: оркестратор не копит историю чанков между стадиями.
4. Embeddings — лёгкий hashing-trick (без загрузки тяжёлой модели); в проде замените на sentence-transformers / API.
5. Парсинг идёт через **Docling**; pypdf / python-docx — только запасной путь, если Docling не смог конвертировать файл.

## Лицензия

MIT
