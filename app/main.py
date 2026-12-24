"""FastAPI アプリケーションのエントリポイント。

起動確認: uv run uvicorn app.main:app
UI（htmx 一覧・登録フォーム）は次フェーズで実装する（AGENTS.md セクション5参照）。
"""

from fastapi import FastAPI

app = FastAPI(title="acquisition-holidays")


@app.get("/health")
def health() -> dict:
    """起動確認用のヘルスチェックエンドポイント。"""
    return {"status": "ok"}