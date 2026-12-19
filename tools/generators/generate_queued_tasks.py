"""Script for adding lots of tasks to the queue for testing."""

from app_utils.scripts import start_django

TASK_AMOUNT = 1_000
MAX_CHUNK_SIZE = 50_000  # upper limit to save memory consumption

start_django()


def main():
    from taskmonitor.core import celery_queues
    from taskmonitor.tests.factories import QueuedTaskRawFactory

    def generate_tasks(amount: int):
        tasks = (QueuedTaskRawFactory() for _ in range(amount))
        celery_queues.add_tasks(queue_name, tasks)

    print(f"Started adding {TASK_AMOUNT:,} tasks to queued tasks...")
    queue_name = celery_queues.default_queue_name()
    runs = TASK_AMOUNT // MAX_CHUNK_SIZE
    for run in range(1, runs + 1):
        print(f"Generating {MAX_CHUNK_SIZE:,} tasks. Run {run} / {runs}")
        generate_tasks(MAX_CHUNK_SIZE)
    generate_tasks(TASK_AMOUNT % MAX_CHUNK_SIZE)
    print(f"Using queue name: {queue_name}")
    print(f"Added {TASK_AMOUNT:,} to queued tasks.")
    celery_queues.tasks_cache.clear()
    print("DONE!")


if __name__ == "__main__":
    main()
