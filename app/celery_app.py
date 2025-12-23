import os
from celery import Celery

redis_url = os.environ.get('REDIS_URL', 'redis://redis:6379/0')

app = Celery('gis_backup', broker=redis_url, backend=redis_url, include=['app.tasks'])

app.conf.update(
    timezone='UTC',
    enable_utc=True,
)

from celery.schedules import crontab

app.conf.beat_schedule = {
    'run-backup-monthly': {
        'task': 'app.tasks.run_backup',
        'schedule': crontab(minute='*'),
    },
}


