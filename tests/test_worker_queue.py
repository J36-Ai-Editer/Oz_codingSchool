import json

from worker import main


class FakeRedis:
    def __init__(self) -> None:
        self.lists: dict[str, list[str]] = {}
        self.published: list[tuple[str, str]] = []

    def rpush(self, key: str, value: str) -> None:
        self.lists.setdefault(key, []).append(value)

    def publish(self, channel: str, value: str) -> None:
        self.published.append((channel, value))

    def lmove(self, source: str, destination: str, source_side: str, destination_side: str):
        values = self.lists.get(source, [])
        if not values:
            return None
        value = values.pop() if source_side == "RIGHT" else values.pop(0)
        if destination_side == "LEFT":
            self.lists.setdefault(destination, []).insert(0, value)
        else:
            self.lists.setdefault(destination, []).append(value)
        return value


def test_invalid_task_is_moved_to_failed_queue_without_crashing() -> None:
    redis_client = FakeRedis()

    main.process_task(redis_client, "not-json")

    failed = redis_client.lists[main.FAILED_QUEUE_NAME]
    assert len(failed) == 1
    assert json.loads(failed[0])["raw_task"] == "not-json"
    assert redis_client.published == []


def test_recovery_moves_processing_tasks_back_to_task_queue(monkeypatch) -> None:
    redis_client = FakeRedis()
    monkeypatch.setattr(main, "PROCESSING_QUEUE_NAME", "queue:processing:test")
    monkeypatch.setattr(main, "TASK_QUEUE_NAME", "queue:tasks")
    redis_client.lists[main.PROCESSING_QUEUE_NAME] = ["first", "second"]

    assert main.recover_incomplete_tasks(redis_client) == 2
    assert redis_client.lists[main.PROCESSING_QUEUE_NAME] == []
    assert redis_client.lists[main.TASK_QUEUE_NAME] == ["first", "second"]
