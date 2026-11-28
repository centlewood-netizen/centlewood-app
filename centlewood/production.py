import os
from urllib.parse import quote, urlsplit

from django.core.exceptions import ImproperlyConfigured

from .settings import *


DEBUG = False
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY')
if not SECRET_KEY:
    raise ImproperlyConfigured('DJANGO_SECRET_KEY must be configured in production.')

ALLOWED_HOSTS = [host.strip() for host in os.environ.get('DJANGO_ALLOWED_HOSTS', '').split(',') if host.strip()]
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured('Set DJANGO_ALLOWED_HOSTS to one or more hostnames.')
if any('*' in host for host in ALLOWED_HOSTS):
    raise ImproperlyConfigured('DJANGO_ALLOWED_HOSTS must not contain a wildcard.')

CORS_ALLOWED_ORIGINS = [
    origin.strip().rstrip('/')
    for origin in os.environ.get('DJANGO_CORS_ALLOWED_ORIGINS', '').split(',')
    if origin.strip()
]
if not CORS_ALLOWED_ORIGINS:
    raise ImproperlyConfigured(
        'Set DJANGO_CORS_ALLOWED_ORIGINS to explicit frontend origins.'
    )
if any('*' in origin for origin in CORS_ALLOWED_ORIGINS):
    raise ImproperlyConfigured(
        'DJANGO_CORS_ALLOWED_ORIGINS must not contain a wildcard.'
    )
for origin in CORS_ALLOWED_ORIGINS:
    parsed_origin = urlsplit(origin)
    if (
        parsed_origin.scheme not in {'http', 'https'}
        or not parsed_origin.netloc
        or parsed_origin.path not in {'', '/'}
        or parsed_origin.query
        or parsed_origin.fragment
        or parsed_origin.username
        or parsed_origin.password
    ):
        raise ImproperlyConfigured(
            f'Invalid frontend origin in DJANGO_CORS_ALLOWED_ORIGINS: {origin!r}.'
        )

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(',')
    if origin.strip()
]
if any('*' in origin for origin in CSRF_TRUSTED_ORIGINS):
    raise ImproperlyConfigured(
        'DJANGO_CSRF_TRUSTED_ORIGINS must not contain a wildcard.'
    )

POSTGRES_PASSWORD = os.environ.get('POSTGRES_PASSWORD', '')
if not POSTGRES_PASSWORD:
    raise ImproperlyConfigured('POSTGRES_PASSWORD must be configured in production.')

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('POSTGRES_DB', 'centlewood'),
        'USER': os.environ.get('POSTGRES_USER', 'centlewood'),
        'PASSWORD': POSTGRES_PASSWORD,
        'HOST': os.environ.get('POSTGRES_HOST', 'db'),
        'PORT': os.environ.get('POSTGRES_PORT', '5432'),
        'CONN_MAX_AGE': int(os.environ.get('POSTGRES_CONN_MAX_AGE', '60')),
        'OPTIONS': {'connect_timeout': 5},
    }
}

REDIS_HOST = os.environ.get('REDIS_HOST', 'redis')
REDIS_PORT = os.environ.get('REDIS_PORT', '6379')
REDIS_PASSWORD = os.environ.get('REDIS_PASSWORD', '')
if not REDIS_PASSWORD:
    raise ImproperlyConfigured('REDIS_PASSWORD must be configured in production.')
_redis_auth = f':{quote(REDIS_PASSWORD, safe="")}@' if REDIS_PASSWORD else ''
_redis_base = f'redis://{_redis_auth}{REDIS_HOST}:{REDIS_PORT}'
REDIS_CACHE_URL = f'{_redis_base}/0'
REDIS_SESSION_URL = f'{_redis_base}/1'
REDIS_CELERY_URL = f'{_redis_base}/2'
REDIS_SESSION_CACHE = {
    'BACKEND': 'django_redis.cache.RedisCache',
    'LOCATION': REDIS_SESSION_URL,
    'OPTIONS': {'CLIENT_CLASS': 'django_redis.client.DefaultClient'},
    'KEY_PREFIX': 'centlewood-session',
    'TIMEOUT': 1209600,
}

CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': REDIS_CACHE_URL,
        'OPTIONS': {'CLIENT_CLASS': 'django_redis.client.DefaultClient'},
        'KEY_PREFIX': 'centlewood',
        'TIMEOUT': 300,
    },
    'sessions': REDIS_SESSION_CACHE,
}
SESSION_ENGINE = 'django.contrib.sessions.backends.cache'
SESSION_CACHE_ALIAS = 'sessions'

REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': os.environ.get('DRF_ANON_THROTTLE_RATE', '60/min'),
        'user': os.environ.get('DRF_USER_THROTTLE_RATE', '300/min'),
    },
}

CELERY_BROKER_URL = REDIS_CELERY_URL
CELERY_RESULT_BACKEND = REDIS_CELERY_URL
CELERY_TASK_ALWAYS_EAGER = False
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_REJECT_ON_WORKER_LOST = True

ELASTICSEARCH_DSL = {
    'default': {
        'hosts': os.environ.get('ELASTICSEARCH_URL', 'http://elasticsearch:9200'),
    }
}

AWS_STORAGE_BUCKET_NAME = os.environ.get('AWS_STORAGE_BUCKET_NAME', '')
if not AWS_STORAGE_BUCKET_NAME:
    raise ImproperlyConfigured('AWS_STORAGE_BUCKET_NAME must be configured for production media storage.')

AWS_S3_REGION_NAME = os.environ.get('AWS_S3_REGION_NAME', 'eu-west-1')
AWS_S3_ENDPOINT_URL = os.environ.get('AWS_S3_ENDPOINT_URL') or None
AWS_S3_ADDRESSING_STYLE = 'virtual'
AWS_S3_FILE_OVERWRITE = False
AWS_DEFAULT_ACL = None
AWS_QUERYSTRING_AUTH = True
AWS_QUERYSTRING_EXPIRE = int(os.environ.get('AWS_QUERYSTRING_EXPIRE', '300'))
AWS_S3_OBJECT_PARAMETERS = {'CacheControl': 'private, max-age=300'}

STORAGES = {
    'default': {'BACKEND': 'storages.backends.s3.S3Storage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
}

SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = os.environ.get('DJANGO_SECURE_SSL_REDIRECT', '1') == '1'
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = int(os.environ.get('DJANGO_HSTS_SECONDS', '31536000'))
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
