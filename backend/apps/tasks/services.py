from apps.tasks.models import Task


def change_task_status(task: Task, status: str) -> Task:
    task.status = status
    task.save(update_fields=("status", "updated_at"))
    return task


def complete_task(task: Task) -> Task:
    return change_task_status(task, Task.Status.COMPLETED)
