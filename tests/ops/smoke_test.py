#!/usr/bin/env python3
"""End-to-end smoke test against a running API (login/password)."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765/api"
SAMPLE = Path(__file__).resolve().parents[2] / "data" / "samples" / "reglament.docx"


def main() -> None:
    if not SAMPLE.exists():
        raise SystemExit(f"Sample missing: {SAMPLE}. Run make_sample_docx.py first.")

    with httpx.Client(base_url=BASE, timeout=60.0) as client:
        health = client.get("/health")
        health.raise_for_status()
        print("health:", health.json())

        login = client.post("/auth/login", json={"username": "admin", "password": "admin123"})
        login.raise_for_status()
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        print("logged in as", login.json()["user"]["username"])

        with SAMPLE.open("rb") as f:
            up = client.post(
                "/documents",
                headers=headers,
                files={
                    "file": (
                        SAMPLE.name,
                        f,
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
                },
            )
        up.raise_for_status()
        doc = up.json()
        doc_id = doc["id"]
        version_id = doc["versions"][0]["id"]
        print("uploaded", doc_id, "v1", version_id)

        for _ in range(40):
            d = client.get(f"/documents/{doc_id}", headers=headers).json()
            st = d["versions"][0]["status"]
            print("status:", st, d["versions"][0].get("status_message"))
            if st == "ready":
                break
            if st == "failed":
                raise SystemExit("processing failed")
            time.sleep(0.5)
        else:
            raise SystemExit("timeout waiting for ready")

        ask = client.post(
            f"/documents/{doc_id}/chat",
            headers=headers,
            json={"version_id": version_id, "question": "Кто утверждает документ?"},
        )
        ask.raise_for_status()
        print("answer:", ask.json()["answer"][:200], "citations:", len(ask.json()["citations"]))

        edit = client.post(
            f"/documents/{doc_id}/edits",
            headers=headers,
            json={
                "version_id": version_id,
                "request_text": "добавь абзац Контроль исполнения — отдел качества",
            },
        )
        edit.raise_for_status()
        proposal = edit.json()
        conf = client.post(
            f"/documents/{doc_id}/edits/{proposal['id']}/confirm",
            headers=headers,
            json={"accept": True},
        )
        conf.raise_for_status()
        v2 = conf.json()
        print("created version", v2.get("version_number"), v2.get("id"))

        v2_id = v2["id"]
        for _ in range(40):
            d = client.get(f"/documents/{doc_id}", headers=headers).json()
            v = next(x for x in d["versions"] if x["id"] == v2_id)
            if v["status"] == "ready":
                break
            if v["status"] == "failed":
                raise SystemExit("v2 failed")
            time.sleep(0.5)

        cmp = client.post(
            f"/documents/{doc_id}/compare",
            headers=headers,
            json={"version_a_id": version_id, "version_b_id": v2_id},
        )
        cmp.raise_for_status()
        print("diff hunks:", len(cmp.json()["text_diff"]), "attr diffs:", len(cmp.json()["attribute_diffs"]))

        denied = client.get("/documents")
        assert denied.status_code == 401, denied.status_code
        print("SMOKE OK")


if __name__ == "__main__":
    main()
