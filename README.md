<div align="center">

<h1>Task Monitor</h1>

[![release](https://img.shields.io/pypi/v/aa-taskmonitor?label=release)](https://pypi.org/project/aa-taskmonitor/)
[![python](https://img.shields.io/pypi/pyversions/aa-taskmonitor)](https://pypi.org/project/aa-taskmonitor/)
[![alliance auth](https://img.shields.io/badge/alliance_auth-4.x_%7C_5.x-blue)](https://gitlab.com/allianceauth/allianceauth)
[![CI/CD](https://github.com/AllianceAuth-Apps/aa-taskmonitor/actions/workflows/ci-cd.yaml/badge.svg)](https://github.com/AllianceAuth-Apps/aa-taskmonitor/actions/workflows/ci-cd.yaml)
[![codecov](https://codecov.io/github/AllianceAuth-Apps/aa-taskmonitor/graph/badge.svg?token=KKl7c1qjGT)](https://codecov.io/github/AllianceAuth-Apps/aa-taskmonitor)

Monitor your Celery tasks and quickly find out why a task failed.

**[Installation](#installation)** · **[Settings](#settings)** · **[Discord](https://discord.gg/zmh52wnfvM)**

<img src="https://raw.githubusercontent.com/AllianceAuth-Apps/aa-taskmonitor/main/assets/task_logs.png" width="700" alt="Task Monitor task log">
<br><br>

</div>

## Features

- **Task log**: See all recently executed Celery tasks, including failed and retried ones, narrow them down with search and filters, and export them as CSV file
- **Task details**: See the parameters, result, exception and full traceback of each task
- **Task queue**: See which tasks are currently waiting to be executed
- **Reports & statistics**: Spot trends and outliers with charts, and compare runs, failures and runtimes of all tasks
- **CLI tool**: Inspect and purge task logs and the queue from the command line

> [!NOTE]
> Task Monitor is an app for [Alliance Auth](https://gitlab.com/allianceauth/allianceauth), the popular community platform for managing EVE Online groups. You need a running Alliance Auth installation to use it.

Task details | Task statistics
:--: | :--:
[![Task details](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-taskmonitor/main/assets/task_log_details.png)](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-taskmonitor/main/assets/task_log_details.png) | [![Task statistics](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-taskmonitor/main/assets/task_statistics.png)](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-taskmonitor/main/assets/task_statistics.png)
**Report: Task runs by app** | **Report: Top tasks**
[![Report: Task runs by app](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-taskmonitor/main/assets/report_task_runs_by_app.png)](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-taskmonitor/main/assets/report_task_runs_by_app.png) | [![Report: Top tasks](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-taskmonitor/main/assets/report_top_tasks.png)](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-taskmonitor/main/assets/report_top_tasks.png)
**Report: Throughput by app** | **Queued tasks**
[![Report: Throughput by app](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-taskmonitor/main/assets/report_throughput_by_app.png)](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-taskmonitor/main/assets/report_throughput_by_app.png) | [![Queued tasks](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-taskmonitor/main/assets/queued_tasks.png)](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-taskmonitor/main/assets/queued_tasks.png)

*All task runs and errors shown are fake.*

## Installation

### Step 1 - Install app

Make sure you are in the virtual environment (venv) of your Alliance Auth installation. Then install the newest release from PyPI:

```bash
pip install aa-taskmonitor
```

### Step 2 - Configure settings

Add `'taskmonitor'` to `INSTALLED_APPS` in your `local.py`.

You can add additional settings if you want to change any defaults. See [Settings](#settings) for the full list.

### Step 3 - Finalize installation

Run migrations:

```bash
python manage.py migrate
```

Copy static files:

```bash
python manage.py collectstatic --noinput
```

Restart your supervisor services for Auth.

You can now find Task Monitor on the admin site. To give access to staff users who are not superusers, see [Permissions](#permissions).

## Updating

Make sure you are in the virtual environment (venv) of your Alliance Auth installation. Then install the newest release from PyPI:

```bash
pip install -U aa-taskmonitor
```

Run migrations:

```bash
python manage.py migrate
```

Copy static files:

```bash
python manage.py collectstatic --noinput
```

Restart your supervisor services for Auth.

### Upgrading from Alliance Auth 4 to 5 with MariaDB

Django 5 stores some fields differently on MariaDB, so you need to recreate the tables of Task Monitor. Otherwise you may see this error in your worker logs: `Data too long for column 'parent_id'`.

> [!WARNING]
> This deletes all task logs.

Remove the tables, ideally before you upgrade Alliance Auth:

```bash
python manage.py migrate taskmonitor zero
```

Create the tables again after the upgrade:

```bash
python manage.py migrate
```

Restart your supervisor services for Auth.

## Permissions

Task Monitor runs entirely on the admin site, so users need staff status to access it. Superusers have all permissions automatically. All other staff users need the permissions below.

Name | Purpose | Code
-- | -- | --
Can view task log | User can see the task logs and download them as CSV file. | `taskmonitor.view_tasklog`
Can delete task log | User can delete task logs. Also requires `taskmonitor.view_tasklog`. | `taskmonitor.delete_tasklog`
Can view report | User can see and recalculate the reports. | `taskmonitor.view_taskreport`
Can view task statistic | User can see the task statistics and clear their cache. | `taskmonitor.view_taskstatistic`
Can view queued task | User can see the currently queued tasks and clear their cache. | `taskmonitor.view_queuedtask`
Can delete queued task | User can purge the task queue. Also requires `taskmonitor.view_queuedtask` to see the button. | `taskmonitor.delete_queuedtask`

## Settings

All settings are optional. To change a default, add the setting to your `local.py` and restart your supervisor services.

Name | Description | Default
-- | -- | --
`TASKMONITOR_APP_NAME_MAPPING_CONFIG` | Shows the tasks of several apps under one app name. See [below](#app-name-mapping) for an example. | `{}`
`TASKMONITOR_DATA_MAX_AGE` | Maximum age of task logs in hours. Older logs are deleted automatically. | `24`
`TASKMONITOR_DELETE_STALE_BATCH_SIZE` | Number of old task logs that are deleted together in one batch. | `5000`
`TASKMONITOR_ENABLED` | Whether tasks are logged. | `True`
`TASKMONITOR_HOUSEKEEPING_FREQUENCY` | How often old task logs are deleted, in minutes. | `30`
`TASKMONITOR_QUEUED_TASKS_ADMIN_LIMIT` | The list of queued tasks is hidden when the queue reaches this size. This prevents crashes caused by high memory consumption. | `100000`
`TASKMONITOR_QUEUED_TASKS_CACHE_TIMEOUT` | How long queued tasks are cached, in seconds. `0` turns the cache off. | `10`
`TASKMONITOR_REPORTS_MAX_AGE` | How long reports are cached, in minutes. | `60`
`TASKMONITOR_REPORTS_MAX_TOP` | Maximum number of items in the top reports, e.g. `10` shows the top ten. | `20`
`TASKMONITOR_TRUNCATE_NESTED_DATA` | Whether nested data in task parameters and results is truncated. See the [FAQ](#what-does-data-truncation-do) for details. | `True`

### App name mapping

The keys are the app names to show, the values are lists of the app names to replace. This example shows all tasks from `my_app_core` and `my_app_extra` under `my_app`:

```python
TASKMONITOR_APP_NAME_MAPPING_CONFIG = {"my_app": ["my_app_core", "my_app_extra"]}
```

## Management Commands

Run the commands with `python manage.py`, e.g. `python manage.py taskmonitorctl inspect logs`.

Name | Description
-- | --
`taskmonitorctl inspect logs` | Show the number of task logs and the storage they use
`taskmonitorctl inspect queue` | Show the number of queued tasks by app and by task
`taskmonitorctl inspect settings` | Show the current settings
`taskmonitorctl purge logs --all` | Delete all task logs
`taskmonitorctl purge queue --all` | Delete all tasks from the queue
`taskmonitorctl purge queue --app-name NAME` | Delete all tasks of an app from the queue
`taskmonitorctl purge queue --task-id ID` | Delete the task with this ID from the queue
`taskmonitorctl purge queue --task-name NAME` | Delete all tasks with this name from the queue

The purge commands ask for confirmation first.

> [!TIP]
> Run any command with `-h` to see all options.

## FAQ

### Can I keep task logs for longer than 24 hours?

Yes, with the setting `TASKMONITOR_DATA_MAX_AGE`. Please keep in mind that this needs more storage: a task log takes about 0.5 KB, so 1,000,000 task logs need about 500 MB. You can check the current size with `taskmonitorctl inspect logs`.

### What does data truncation do?

It removes nested data from the parameters and results of a task before they are stored. This saves storage and makes the task logs easier to read. You can turn it off with the setting `TASKMONITOR_TRUNCATE_NESTED_DATA`.

Data | Before | After
-- | -- | --
Args | `[1, [2, 3], 4]` | `[1, [], 4]`
Kwargs | `{"a": [1, 2], "b": 3}` | `{"a": [], "b": 3}`
Result | `[[], [], []]` | `[]`

### How is this app different from Flower?

[Flower](https://flower.readthedocs.io/en/latest/) shows more technical details and also the tasks that are currently running, which makes it a good choice for developers. However, it is not designed to store a large number of task logs. Task Monitor is a better fit for Alliance Auth, where 100,000 or more tasks per day are common.

## Support & Contribution

For bugs and feature requests, please open an [issue](https://github.com/AllianceAuth-Apps/aa-taskmonitor/issues). For questions, join our [Discord](https://discord.gg/zmh52wnfvM) server.

Contributions are welcome! Please discuss your idea on Discord first.
