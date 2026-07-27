from __future__ import annotations

import json
import logging
import os
import socket
import time
from pathlib import Path
from typing import Any

from redis import Redis
from redis.exceptions import RedisError, TimeoutError as RedisTimeoutError

from worker.model import InvalidImageError, predict_pneumonia
from worker.redis_client import get_redis_client


TASK_QUEUE_NAME = os.getenv("AI_PREDICTION_QUEUE", "ai:prediction:tasks")
RESULT_CHANNEL_PREFIX = os.getenv(
    "AI_PREDICTION_RESULT_CHANNEL_PREFIX",
    "ai:prediction:result",
)
FAILED_QUEUE_NAME = os.getenv("AI_PREDICTION_FAILED_QUEUE", "ai:prediction:failed")
PROCESSING_QUEUE_NAME = (
    f"{TASK_QUEUE_NAME}:processing:{os.getenv('AI_WORKER_ID', socket.gethostname())}"
)
MEDIA_ROOT = Path(os.getenv("MEDIA_ROOT", "/app/media")).resolve()
POLL_TIMEOUT_SECONDS = int(os.getenv("AI_WORKER_POLL_TIMEOUT_SECONDS", "5"))

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s [ai-worker] %(message)s",
)
logger = logging.getLogger(__name__)


def resolve_image_path(image_path: str) -> Path:
    """Worker 컨테이너 내부의 안전한 이미지 파일 경로로 변환한다."""

    raw_path = Path(image_path)
    if raw_path.is_absolute():
        resolved = raw_path.resolve()
    else:
        relative = image_path.lstrip("/")
        if relative.startswith("media/"):
            relative = relative[len("media/") :]
        resolved = (MEDIA_ROOT / relative).resolve()

    try:
        resolved.relative_to(MEDIA_ROOT)
    except ValueError as exc:
        raise ValueError("이미지 경로가 media 디렉터리 밖을 가리킵니다.") from exc

    if not resolved.is_file():
        raise FileNotFoundError(f"이미지 파일을 찾을 수 없습니다: {resolved}")
    return resolved


def publish_result(redis_client: Redis, task_id: str, payload: dict[str, Any]) -> None:
    channel = f"{RESULT_CHANNEL_PREFIX}:{task_id}"
    redis_client.publish(channel, json.dumps(payload, ensure_ascii=False))


def _save_failed_task(redis_client: Redis, raw_task: str, detail: str) -> None:
    redis_client.rpush(
        FAILED_QUEUE_NAME,
        json.dumps(
            {
                "raw_task": raw_task,
                "detail": detail,
                "failed_at": int(time.time()),
            },
            ensure_ascii=False,
        ),
    )


def process_task(redis_client: Redis, raw_task: str) -> None:
    task_id: str | None = None
    record_id: int | None = None
    try:
        task = json.loads(raw_task)
        task_id = str(task["task_id"])
        record_id = int(task["record_id"])
        image_path = resolve_image_path(str(task["image_path"]))
        logger.info("prediction started task_id=%s record_id=%s", task_id, record_id)
        prediction = predict_pneumonia(image_path)
        publish_result(
            redis_client,
            task_id,
            {
                "task_id": task_id,
                "record_id": record_id,
                "status": "completed",
                "is_pneumonia": prediction.is_pneumonia,
                "confidence": prediction.confidence,
                "label": prediction.label,
                "probabilities": prediction.probabilities,
                "ai_model": task.get("ai_model", "SimpleCNN-v1"),
                "heatmap_url": "",
            },
        )
        logger.info("prediction completed task_id=%s record_id=%s", task_id, record_id)
    except InvalidImageError as exc:
        if task_id is not None:
            publish_result(
                redis_client,
                task_id,
                {
                    "task_id": task_id,
                    "record_id": record_id,
                    "status": "failed",
                    "error_type": "invalid_image",
                    "detail": str(exc),
                },
            )
        _save_failed_task(redis_client, raw_task, str(exc))
    except Exception as exc:  # noqa: BLE001 - worker는 장애를 결과 채널로 알려야 한다.
        logger.exception("prediction failed task_id=%s record_id=%s", task_id, record_id)
        _save_failed_task(redis_client, raw_task, str(exc))
        if task_id is not None:
            publish_result(
                redis_client,
                task_id,
                {
                    "task_id": task_id,
                    "record_id": record_id,
                    "status": "failed",
                    "error_type": "prediction_failed",
                    "detail": "AI 예측 처리 중 오류가 발생했습니다.",
                },
            )


def recover_incomplete_tasks(redis_client: Redis) -> int:
    """이 Worker가 비정상 종료 전에 가져간 작업을 원래 큐로 되돌린다."""

    recovered = 0
    while redis_client.lmove(PROCESSING_QUEUE_NAME, TASK_QUEUE_NAME, "RIGHT", "LEFT"):
        recovered += 1
    return recovered


def run() -> None:
    redis_client = get_redis_client()
    recovered = recover_incomplete_tasks(redis_client)
    logger.info(
        "worker started queue=%s processing_queue=%s recovered=%s media_root=%s",
        TASK_QUEUE_NAME,
        PROCESSING_QUEUE_NAME,
        recovered,
        MEDIA_ROOT,
    )
    while True:
        try:
            raw_task = redis_client.blmove(
                TASK_QUEUE_NAME,
                PROCESSING_QUEUE_NAME,
                timeout=POLL_TIMEOUT_SECONDS,
                src="LEFT",
                dest="RIGHT",
            )
            if raw_task is None:
                continue
            process_task(redis_client, raw_task)
            redis_client.lrem(PROCESSING_QUEUE_NAME, 1, raw_task)
        except RedisTimeoutError:
            continue
        except RedisError:
            logger.exception("redis error; retrying soon")
            time.sleep(3)
        except json.JSONDecodeError:
            logger.exception("invalid task payload skipped")


if __name__ == "__main__":
    run()
