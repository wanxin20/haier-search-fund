"""多模态 Embedding 服务 — 适配阿里云 DashScope qwen3-vl-embedding。

配置从 system_config 表的 'embedding_model' key 动态读取，支持热更新。
文本、图片、视频三种模态共享同一向量空间。
"""

from __future__ import annotations

import logging
from typing import Any, Sequence

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.models.config import SystemConfig

logger = logging.getLogger(__name__)

# ── 配置缓存（进程内） ────────────────────────────────────────────

_config_cache: dict[str, Any] | None = None


async def load_embedding_config(db: AsyncSession) -> dict[str, Any]:
    """从 system_config 表加载 embedding_model 配置，带内存缓存。"""
    global _config_cache
    if _config_cache is not None:
        return _config_cache
    result = await db.execute(
        select(SystemConfig).where(SystemConfig.key == "embedding_model")
    )
    cfg = result.scalar_one_or_none()
    if not cfg or not cfg.value:
        raise RuntimeError(
            "system_config 中缺少 'embedding_model' 配置项，请先执行 003 迁移脚本"
        )
    _config_cache = cfg.value
    return _config_cache


def invalidate_embedding_config_cache() -> None:
    """管理员更新配置后调用，清除缓存使下次请求重新从 DB 加载。"""
    global _config_cache
    _config_cache = None


# ── 复用的 httpx 客户端（进程生命周期内） ──────────────────────────

_http_client: httpx.AsyncClient | None = None


def _get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(timeout=120)
    return _http_client


class EmbeddingService:
    """调用 qwen3-vl-embedding 生成多模态向量。"""

    async def embed_texts(
        self,
        db: AsyncSession,
        texts: Sequence[str],
    ) -> list[list[float]]:
        """批量文本 → 各自独立的 1024 维向量。"""
        if not texts:
            return []
        cfg = await load_embedding_config(db)
        return await self._embed_batch(
            cfg,
            items=list(texts),
            key="text",
            batch_size=20,
        )

    async def embed_single_text(self, db: AsyncSession, text: str) -> list[float]:
        results = await self.embed_texts(db, [text])
        return results[0]

    async def embed_image(
        self,
        db: AsyncSession,
        image_url: str,
    ) -> list[float]:
        """单张图片 → 向量。支持 https:// URL 或 data:image/...;base64,... Data URI。"""
        cfg = await load_embedding_config(db)
        resp = await self._call_api(cfg, [{"image": image_url}], enable_fusion=False)
        return resp["output"]["embeddings"][0]["embedding"]

    async def embed_images(
        self,
        db: AsyncSession,
        image_urls: Sequence[str],
    ) -> list[list[float]]:
        """批量图片 → 各自独立向量。"""
        if not image_urls:
            return []
        cfg = await load_embedding_config(db)
        max_per_req = int(cfg.get("max_images_per_request", 5))
        return await self._embed_batch(
            cfg,
            items=list(image_urls),
            key="image",
            batch_size=max_per_req,
        )

    async def embed_video(
        self,
        db: AsyncSession,
        video_url: str,
    ) -> list[float]:
        """视频 → 向量（模型自动抽帧）。video_url 必须为公网可访问的 URL。"""
        cfg = await load_embedding_config(db)
        resp = await self._call_api(
            cfg,
            [{"video": video_url}],
            enable_fusion=False,
            extra_params={
                "fps": cfg.get("video_fps", 0.5),
                "max_video_frames": int(cfg.get("max_video_frames", 8)),
            },
        )
        return resp["output"]["embeddings"][0]["embedding"]

    async def embed_fusion(
        self,
        db: AsyncSession,
        text: str | None = None,
        image_url: str | None = None,
    ) -> list[float]:
        """融合模式 — 文本+图片合并为单一向量（跨模态搜索用）。"""
        cfg = await load_embedding_config(db)
        contents: list[dict[str, Any]] = []
        if text:
            contents.append({"text": text})
        if image_url:
            contents.append({"image": image_url})
        if not contents:
            raise ValueError("embed_fusion 至少需要提供 text 或 image_url")
        resp = await self._call_api(cfg, contents, enable_fusion=True)
        return resp["output"]["embeddings"][0]["embedding"]

    # ── 内部方法 ──────────────────────────────────────────────

    async def _embed_batch(
        self,
        cfg: dict[str, Any],
        items: list[str],
        key: str,
        batch_size: int,
    ) -> list[list[float]]:
        """统一的批处理逻辑：按 batch_size 分批调用 DashScope，按 index 排序返回。"""
        all_embeddings: list[list[float]] = []
        for i in range(0, len(items), batch_size):
            batch: list[str] = items[i : i + batch_size]
            contents: list[dict[str, Any]] = [{key: v} for v in batch]
            resp: dict[str, Any] = await self._call_api(
                cfg, contents, enable_fusion=False
            )
            embs: list[dict[str, Any]] = resp["output"]["embeddings"]
            embs.sort(key=lambda e: e["index"])
            all_embeddings.extend([e["embedding"] for e in embs])
        return all_embeddings

    async def _call_api(
        self,
        cfg: dict[str, Any],
        contents: list[dict[str, Any]],
        enable_fusion: bool = False,
        extra_params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """发送请求到 DashScope multimodal-embedding 端点。"""
        params: dict[str, Any] = {
            "dimension": int(cfg.get("dimension", 1024)),
            "output_type": "dense",
            "enable_fusion": enable_fusion,
        }
        if extra_params:
            params.update(extra_params)

        payload: dict[str, Any] = {
            "model": cfg.get("model", "qwen3-vl-embedding"),
            "input": {"contents": contents},
            "parameters": params,
        }

        client = _get_http_client()
        resp = await client.post(
            cfg["api_url"],
            headers={
                "Authorization": f"Bearer {cfg['api_key']}",
                "Content-Type": "application/json",
            },
            json=payload,
        )
        if resp.status_code != 200:
            logger.error(
                "DashScope embedding 请求失败: status=%s body=%s",
                resp.status_code,
                resp.text[:500],
            )
            resp.raise_for_status()

        data: dict[str, Any] = resp.json()
        usage: dict[str, Any] | None = data.get("usage")
        if usage:
            logger.debug(
                "DashScope usage: input_tokens=%s image_tokens=%s",
                usage.get("input_tokens"),
                usage.get("image_tokens"),
            )
        return data
