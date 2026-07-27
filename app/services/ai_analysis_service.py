from __future__ import annotations

import asyncio
import json
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, status
from redis.exceptions import RedisError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.redis_client import get_redis_client
from app.models.ai_analysis_result import AIAnalysisResult
from app.repositories import ai_analysis_repository


AI_MODEL_NAME = "SimpleCNN-v1"
MEDIA_URL_PREFIX = "/media/"


def _resolve_media_path(image_url: str) -> Path:
    if not image_url.startswith(MEDIA_URL_PREFIX):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="저장된 X-ray 이미지 경로가 올바르지 않습니다.",
        )

    media_root = (Path.cwd() / "media").resolve()
    image_path = (Path.cwd() / image_url.lstrip("/")).resolve()
    try:
        image_path.relative_to(media_root)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="저장된 X-ray 이미지 경로가 올바르지 않습니다.",
        ) from exc

    if not image_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="저장된 X-ray 이미지 파일을 찾을 수 없습니다.",
        )
    return image_path


def _serialize_task(
    *,
    task_id: str,
    record_id: int,
    image_path: Path,
) -> str:
    return json.dumps(
        {
            "task_id": task_id,
            "record_id": record_id,
            "image_path": str(image_path),
            "ai_model": AI_MODEL_NAME,
        },
        ensure_ascii=False,
    )


async def _request_prediction_from_worker(
    *,
    record_id: int,
    image_path: Path,
) -> dict[str, object]:
    redis_client = get_redis_client()
    task_id = uuid4().hex
    result_channel = f"{settings.AI_PREDICTION_RESULT_CHANNEL_PREFIX}:{task_id}"

    async with redis_client.pubsub() as pubsub:
        # Worker가 매우 빠르게 응답해도 메시지를 놓치지 않도록 구독을 먼저 완료한다.
        await pubsub.subscribe(result_channel)
        await redis_client.rpush(
            settings.AI_PREDICTION_QUEUE,
            _serialize_task(task_id=task_id, record_id=record_id, image_path=image_path),
        )

        deadline = asyncio.get_running_loop().time() + settings.AI_PREDICTION_TIMEOUT_SECONDS
        while True:
            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                raise HTTPException(
                    status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                    detail="AI 예측 작업 응답 시간이 초과되었습니다.",
                )

            message = await pubsub.get_message(
                ignore_subscribe_messages=True,
                timeout=min(1.0, remaining),
            )
            if message is None:
                continue

            try:
                payload = json.loads(message["data"])
            except json.JSONDecodeError as exc:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="AI Worker 응답 형식이 올바르지 않습니다.",
                ) from exc

            if payload.get("status") == "completed":
                return payload
            if payload.get("error_type") == "invalid_image":
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=str(payload.get("detail") or "올바른 흉부 X-ray 이미지가 아닙니다."),
                )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(payload.get("detail") or "AI Worker 예측 작업이 실패했습니다."),
            )


async def _request_prediction_locally(image_path: Path) -> dict[str, object]:
    # 테스트 환경 또는 Redis가 준비되지 않은 로컬 개발 환경을 위한 안전장치다.
    # Docker 분리 실행 환경에서는 Redis/Worker 경로가 사용된다.
    from worker.model import InvalidImageError, predict_pneumonia

    try:
        prediction = await run_in_threadpool(predict_pneumonia, image_path)
    except InvalidImageError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return {
        "status": "completed",
        "is_pneumonia": prediction.is_pneumonia,
        "confidence": prediction.confidence,
        "ai_model": AI_MODEL_NAME,
        "heatmap_url": "",
    }


async def _request_prediction(image_path: Path, record_id: int) -> dict[str, object]:
    try:
        return await _request_prediction_from_worker(record_id=record_id, image_path=image_path)
    except RedisError as exc:
        if not settings.AI_PREDICTION_FALLBACK_TO_LOCAL:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Redis 작업 큐에 연결할 수 없습니다.",
            ) from exc
        return await _request_prediction_locally(image_path)


async def predict_record(
    db: AsyncSession,
    record_id: int,
) -> AIAnalysisResult:
    record = await ai_analysis_repository.get_record_with_xrays(db, record_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="진료기록을 찾을 수 없습니다.",
        )
    if not record.xray_images:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="진료기록에 등록된 X-ray 이미지가 없습니다.",
        )

    latest_xray = max(record.xray_images, key=lambda image: image.id)
    cached = await ai_analysis_repository.get_by_xray_image_and_model(
        db,
        latest_xray.id,
        AI_MODEL_NAME,
    )
    if cached is not None:
        return cached

    image_path = _resolve_media_path(latest_xray.image_url)
    prediction = await _request_prediction(image_path, record.id)

    analysis = AIAnalysisResult(
        record_id=record.id,
        xray_image_id=latest_xray.id,
        is_pneumonia=bool(prediction["is_pneumonia"]),
        confidence=Decimal(f"{float(prediction['confidence']) * 100:.2f}"),
        heatmap_url=str(prediction.get("heatmap_url") or ""),
        ai_model=str(prediction.get("ai_model") or AI_MODEL_NAME),
    )
    try:
        created = await ai_analysis_repository.create(db, analysis)
        await db.commit()
        return created
    except IntegrityError:
        # 동시에 동일 이미지·모델 요청이 처리된 경우, 먼저 저장된 결과를 재사용한다.
        await db.rollback()
        cached = await ai_analysis_repository.get_by_xray_image_and_model(
            db,
            latest_xray.id,
            AI_MODEL_NAME,
        )
        if cached is not None:
            return cached
        raise


async def list_record_analyses(
    db: AsyncSession,
    record_id: int,
) -> list[AIAnalysisResult]:
    record = await ai_analysis_repository.get_record_with_xrays(db, record_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="진료기록을 찾을 수 없습니다.",
        )
    return await ai_analysis_repository.list_by_record(db, record_id)
