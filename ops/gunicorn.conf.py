import math
import os
from pathlib import Path


def _read_cgroup_cpu_quota():
    cpu_max = Path('/sys/fs/cgroup/cpu.max')
    if cpu_max.is_file():
        quota, period = cpu_max.read_text().split()
        if quota != 'max':
            return max(1, math.ceil(int(quota) / int(period)))

    quota_path = Path('/sys/fs/cgroup/cpu/cpu.cfs_quota_us')
    period_path = Path('/sys/fs/cgroup/cpu/cpu.cfs_period_us')
    if quota_path.is_file() and period_path.is_file():
        quota = int(quota_path.read_text())
        period = int(period_path.read_text())
        if quota > 0 and period > 0:
            return max(1, math.ceil(quota / period))
    return None


def _available_cpus():
    try:
        affinity_cpus = len(os.sched_getaffinity(0))
    except AttributeError:
        affinity_cpus = os.cpu_count() or 1

    quota_cpus = _read_cgroup_cpu_quota()
    return max(1, min(affinity_cpus, quota_cpus) if quota_cpus else affinity_cpus)


def _configured_workers():
    configured = os.environ.get('GUNICORN_WORKERS', '').strip()
    if not configured:
        return max(4, 2 * _available_cpus() + 1)

    try:
        value = int(configured)
    except ValueError as exc:
        raise RuntimeError('GUNICORN_WORKERS must be an integer >= 4.') from exc
    if value < 4:
        raise RuntimeError('GUNICORN_WORKERS must be at least 4.')
    return value


def _configured_threads():
    try:
        value = int(os.environ.get('GUNICORN_THREADS', '4'))
    except ValueError as exc:
        raise RuntimeError('GUNICORN_THREADS must be a positive integer.') from exc
    if value < 1:
        raise RuntimeError('GUNICORN_THREADS must be a positive integer.')
    return value


bind = '0.0.0.0:8000'
workers = _configured_workers()
worker_class = 'gthread'
threads = _configured_threads()
backlog = 2048
timeout = 120
graceful_timeout = 30
keepalive = 5
max_requests = 1000
max_requests_jitter = 100
limit_request_line = 4094
limit_request_fields = 100
limit_request_field_size = 8190
worker_tmp_dir = '/dev/shm'
accesslog = '-'
errorlog = '-'
capture_output = True
loglevel = os.environ.get('GUNICORN_LOG_LEVEL', 'info')
