"""Thin LLM client. Sub-agents call this with *already retrieved* snippets only."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger("docwork.llm")


class LLMClient:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.fallback_to_mock = False
        self.last_error: str | None = None

    @property
    def use_mock(self) -> bool:
        return self.settings.use_mock_llm or not self.settings.llm_api_key

    @property
    def mode_label(self) -> str:
        """Human-readable mode for UI /health."""
        if self.use_mock and not self.fallback_to_mock:
            return "Mock"
        if self.fallback_to_mock:
            return "Live -> Mock"
        return "Live"

    async def complete(
        self,
        *,
        system: str,
        user: str,
        temperature: float = 0.2,
        max_tokens: int = 1200,
    ) -> str:
        # Explicit mock from config — do not call the network.
        if self.settings.use_mock_llm or not self.settings.llm_api_key:
            return self._mock_complete(system=system, user=user)

        base = (self.settings.llm_base_url or "").strip()
        if not base.startswith(("http://", "https://")):
            raise ValueError(
                "Некорректный LLM_BASE_URL в .env: нужен адрес с https:// "
                "(для Groq: https://api.groq.com/openai/v1)"
            )
        url = base.rstrip("/") + "/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.settings.llm_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.settings.llm_model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
                self.fallback_to_mock = False
                self.last_error = None
                return data["choices"][0]["message"]["content"]
        except Exception as exc:
            # DNS/firewall (WinError 11001), timeouts, 4xx/5xx — keep product usable.
            self.fallback_to_mock = True
            self.last_error = str(exc)
            logger.warning("LLM API failed (%s); Live -> Mock", exc)
            return self._mock_complete(system=system, user=user)

    async def complete_json(
        self,
        *,
        system: str,
        user: str,
        temperature: float = 0.1,
    ) -> dict[str, Any]:
        raw = await self.complete(system=system + "\nОтвечай ТОЛЬКО валидным JSON.", user=user, temperature=temperature)
        return _extract_json(raw)

    def _mock_complete(self, *, system: str, user: str) -> str:
        """Deterministic offline answers from provided context blocks."""
        # Attribute extraction path
        if "атрибут" in system.lower() or "attribute" in system.lower() or "извлеки" in system.lower():
            return json.dumps(_mock_attributes(user), ensure_ascii=False)

        # Edit path
        if "редакт" in system.lower() or "edit" in system.lower() or "правк" in system.lower():
            return _mock_edit(user)

        # Q&A path — default
        return _mock_qa(user)


def _extract_json(raw: str) -> dict[str, Any]:
    raw = raw.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", raw)
        if match:
            return json.loads(match.group(0))
        raise


def _mock_qa(user: str) -> str:
    # Expect context blocks marked as [locator]
    blocks = re.findall(r"\[([^\]]+)\]\s*(.+?)(?=\n\[|\Z)", user, flags=re.S)
    question_match = re.search(r"Вопрос:\s*(.+)", user, flags=re.S)
    question = (question_match.group(1).strip() if question_match else "").lower()

    if not blocks:
        return json.dumps(
            {
                "answer": "В выбранной версии документа недостаточно информации для ответа.",
                "insufficient": True,
                "used_locators": [],
            },
            ensure_ascii=False,
        )

    # Score blocks by keyword overlap
    q_tokens = set(re.findall(r"[\wа-яА-ЯёЁ]{3,}", question.lower()))
    scored: list[tuple[float, str, str]] = []
    for loc, text in blocks:
        t_tokens = set(re.findall(r"[\wа-яА-ЯёЁ]{3,}", text.lower()))
        overlap = len(q_tokens & t_tokens)
        scored.append((overlap + 0.01 * min(len(text), 200) / 200, loc, text.strip()))
    scored.sort(reverse=True)
    best = scored[:3]
    if best[0][0] < 1:
        return json.dumps(
            {
                "answer": "По найденным фрагментам нельзя уверенно ответить на вопрос. Уточните формулировку или выберите другую версию.",
                "insufficient": True,
                "used_locators": [b[1] for b in best[:1]],
            },
            ensure_ascii=False,
        )

    snippets = " ".join(b[2][:280] for b in best)
    answer = f"На основании фрагментов документа: {snippets}"
    if len(answer) > 900:
        answer = answer[:897] + "…"
    return json.dumps(
        {
            "answer": answer,
            "insufficient": False,
            "used_locators": [b[1] for b in best],
        },
        ensure_ascii=False,
    )


def _mock_attributes(user: str) -> dict[str, Any]:
    text = user.lower()
    attrs: list[dict[str, Any]] = []

    def find_sentence(keywords: list[str]) -> tuple[str | None, str | None]:
        for line in user.split("\n"):
            low = line.lower()
            if any(k in low for k in keywords) and len(line.strip()) > 10:
                return line.strip()[:400], None
        return None, None

    process_val, _ = find_sentence(["процесс", "процедур", "регламент", "workflow"])
    attrs.append(
        {
            "key": "process",
            "label": "Процесс",
            "value": process_val or None,
            "status": "found" if process_val else "missing",
            "source_fragment": process_val,
            "source_locator": None,
            "normalized_date": None,
        }
    )

    purpose_val, _ = find_sentence(["цель", "назначен", "purpose", "для того"])
    attrs.append(
        {
            "key": "purpose",
            "label": "Назначение документа",
            "value": purpose_val or None,
            "status": "found" if purpose_val else "missing",
            "source_fragment": purpose_val,
            "source_locator": None,
            "normalized_date": None,
        }
    )

    parties_val, _ = find_sentence(["ответствен", "исполнител", "утверд", "директор", "менеджер"])
    status = "found" if parties_val else "missing"
    if parties_val and ("или" in parties_val.lower() or "/" in parties_val):
        status = "ambiguous"
    attrs.append(
        {
            "key": "parties",
            "label": "Ответственные",
            "value": parties_val or None,
            "status": status,
            "source_fragment": parties_val,
            "source_locator": None,
            "normalized_date": None,
        }
    )

    date_match = re.search(
        r"(\d{1,2}[./]\d{1,2}[./]\d{2,4}|\d{4}-\d{2}-\d{2})",
        user,
    )
    date_line = None
    if date_match:
        for line in user.split("\n"):
            if date_match.group(1) in line:
                date_line = line.strip()[:400]
                break
    norm = None
    if date_match:
        raw = date_match.group(1)
        norm = _normalize_date(raw)
    attrs.append(
        {
            "key": "dates",
            "label": "Даты",
            "value": date_line or (date_match.group(0) if date_match else None),
            "status": "found" if date_match else "missing",
            "source_fragment": date_line or (date_match.group(0) if date_match else None),
            "source_locator": None,
            "normalized_date": norm,
        }
    )
    # silence unused
    _ = text
    return {"attributes": attrs}


def _normalize_date(raw: str) -> str | None:
    raw = raw.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        return raw
    m = re.fullmatch(r"(\d{1,2})[./](\d{1,2})[./](\d{2,4})", raw)
    if not m:
        return None
    d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if y < 100:
        y += 2000
    return f"{y:04d}-{mo:02d}-{d:02d}"


def _mock_edit(user: str) -> str:
    # Extract original text and instruction
    orig_match = re.search(r"===TEXT===\s*([\s\S]*?)\s*===END===", user)
    req_match = re.search(r"Запрос на правку:\s*(.+)", user, flags=re.S)
    original = orig_match.group(1) if orig_match else user
    request = (req_match.group(1).strip() if req_match else "").lower()

    lines = original.splitlines()
    new_lines = list(lines)

    # Simple deterministic transforms for demo
    if "удали" in request or "убери" in request:
        # remove lines containing a keyword after the verb
        tokens = re.findall(r"[\wа-яА-ЯёЁ]{4,}", request)
        stop = {"удали", "убери", "строку", "абзац", "текст", "пожалуйста"}
        keys = [t for t in tokens if t not in stop]
        if keys:
            new_lines = [ln for ln in lines if not any(k in ln.lower() for k in keys)]
    elif "замени" in request or "заменить" in request:
        m = re.search(r"[«\"](.+?)[»\"]\s*на\s*[«\"](.+?)[»\"]", request)
        if m:
            new_lines = [ln.replace(m.group(1), m.group(2)) for ln in lines]
        else:
            new_lines = lines + ["", f"[Правка] {request}"]
    elif "добавь" in request or "добавить" in request:
        addition = re.sub(r".*?(добавь|добавить)\s*", "", request, count=1, flags=re.I).strip()
        new_lines = lines + ["", addition or "[Добавлено по запросу]"]
    else:
        new_lines = lines + ["", f"[Изменено по запросу] {request}"]

    proposed = "\n".join(new_lines).strip()
    return json.dumps({"proposed_text": proposed, "summary": "Черновик правки подготовлен."}, ensure_ascii=False)


_llm: LLMClient | None = None


def get_llm() -> LLMClient:
    global _llm
    if _llm is None:
        _llm = LLMClient()
    return _llm
