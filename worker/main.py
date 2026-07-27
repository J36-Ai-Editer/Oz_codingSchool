from __future__ import annotations

import json
import logging
import os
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


def process_task(redis_client: Redis, raw_task: str) -> None:
    task = json.loads(raw_task)
    task_id = str(task["task_id"])
    record_id = int(task["record_id"])
    image_path = resolve_image_path(str(task["image_path"]))

    logger.info("prediction started task_id=%s record_id=%s", task_id, record_id)
    try:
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
    except Exception as exc:  # noqa: BLE001 - worker는 장애를 결과 채널로 알려야 한다.
        logger.exception("prediction failed task_id=%s record_id=%s", task_id, record_id)
        failed_payload = {
            "task_id": task_id,
            "record_id": record_id,
            "raw_task": raw_task,
            "detail": str(exc),
            "failed_at": int(time.time()),
        }
        redis_client.rpush(FAILED_QUEUE_NAME, json.dumps(failed_payload, ensure_ascii=False))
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


def run() -> None:
    redis_client = get_redis_client()
    logger.info("worker started queue=%s media_root=%s", TASK_QUEUE_NAME, MEDIA_ROOT)
    while True:
        try:
            item = redis_client.blpop(TASK_QUEUE_NAME, timeout=POLL_TIMEOUT_SECONDS)
            if item is None:
                continue
            _, raw_task = item
            process_task(redis_client, raw_task)
        except RedisTimeoutError:
            continue
        except RedisError:
            logger.exception("redis error; retrying soon")
            time.sleep(3)
        except json.JSONDecodeError:
            logger.exception("invalid task payload skipped")


if __name__ == "__main__":
    run()
