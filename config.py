import os

basedir = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-only-change-me-in-production')
    # ============================================================
    #  КЭШИРОВАНИЕ (Flask-Caching)
    #  На сервере — Redis (общий кэш для всех gunicorn-воркеров),
    #  локально — SimpleCache (если Redis нет).
    # ============================================================
    CACHE_TYPE = os.environ.get('CACHE_TYPE', 'RedisCache')
    CACHE_REDIS_URL = os.environ.get('CACHE_REDIS_URL', 'redis://localhost:6379/1')
    CACHE_DEFAULT_TIMEOUT = int(os.environ.get('CACHE_DEFAULT_TIMEOUT', 10))
    CACHE_KEY_PREFIX = 'workspace:'
    # ============================================================
    #  БАЗА ДАННЫХ
    #  Приоритет у DATABASE_URL из окружения (PostgreSQL на сервере).
    #  Если переменной нет — локально используется SQLite (workspace.db),
    #  чтобы не ставить PostgreSQL на Mac для разработки.
    # ============================================================
    DATABASE_URL = os.environ.get('DATABASE_URL')
    if DATABASE_URL:
        # SQLAlchemy 2.x не понимает postgres://, только postgresql://
        if DATABASE_URL.startswith('postgres://'):
            DATABASE_URL = DATABASE_URL.replace('postgres://', 'postgresql://', 1)
        SQLALCHEMY_DATABASE_URI = DATABASE_URL
    else:
        SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(basedir, 'workspace.db')

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # ============================================================
    #  ПУЛ СОЕДИНЕНИЙ SQLALCHEMY
    #  Решает проблему "server closed the connection unexpectedly"
    #  в Celery-воркерах (соединение простаивает и Postgres его закрывает).
    # ============================================================
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_pre_ping': True,       # проверять соединение перед каждым запросом
        'pool_recycle': 280,         # пересоздавать соединение каждые 280 сек
        'pool_size': 10,             # размер пула
        'max_overflow': 20,          # максимум дополнительных соединений
    }

    # ============================================================
    #  ЗАГРУЗКА ФАЙЛОВ
    # ============================================================
    UPLOAD_FOLDER = os.path.join(basedir, 'uploads')
    MAX_CONTENT_LENGTH = 100 * 1024 * 1024  # 100 MB

    # ============================================================
    #  СЕССИИ
    # ============================================================
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'

    # ============================================================
    #  ПОЧТА
    # ============================================================
    MAIL_SERVER = os.environ.get('MAIL_SERVER', 'smtp.yandex.ru')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 465))
    MAIL_USE_SSL = os.environ.get('MAIL_USE_SSL', 'true').lower() == 'true'
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'false').lower() == 'true'
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME', '')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD', '')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER') or os.environ.get('MAIL_USERNAME', '')

    # ============================================================
    #  WEB PUSH (VAPID)
    # ============================================================
    VAPID_PUBLIC_KEY = 'BEv4tebHUcKzUGBtwZHmpWOyjNL5b5dG8IK-Gel3z03W7W7NB-snmvPtGu7PvnlAFhGbji77Kia0pXCJHoE2SR4'
    VAPID_PRIVATE_KEY_PATH = os.path.join(basedir, 'vapid_private.pem')
    VAPID_CLAIM_EMAIL = 'mailto:numinga27@yandex.ru'

    # ============================================================
    #  ВЕРСИЯ ПРИЛОЖЕНИЯ
    #  Меняй при каждом релизе APK!
    # ============================================================
    APP_VERSION = '1.0.1'
    APP_VERSION_CODE = 5
    APP_RELEASE_NOTES = 'Добавлена техподдержка, улучшен интерфейс'
    APP_VERSION_DATE = '2026-10-23'  # дата релиза (для отображения)
    APP_UPDATE_URL = 'https://workspace-kvk.duckdns.org'  # куда вести при обновлении