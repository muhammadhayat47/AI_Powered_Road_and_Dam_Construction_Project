import os
from dotenv import load_dotenv

# Load .env file
base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
load_dotenv(os.path.join(base_dir, '.env'))


class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'road-dam-construction-management-secret-key-2026')
    DEBUG = False
    TESTING = False

    # Database Configuration
    DB_HOST = os.getenv('DB_HOST', 'localhost')
    DB_PORT = int(os.getenv('DB_PORT', 3306))
    DB_USER = os.getenv('DB_USER', 'root')
    DB_PASSWORD = os.getenv('DB_PASSWORD', 'khan2566')
    DB_NAME = os.getenv('DB_NAME', 'road_dam_db')
    DB_POOL_NAME = 'road_dam_pool'
    DB_POOL_SIZE = 5

    # File paths
    BASE_DIR = base_dir
    ML_MODEL_DIR = os.path.join(base_dir, 'ml', 'models')

    # Security settings
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB max


class DevelopmentConfig(Config):
    DEBUG = True


class TestingConfig(Config):
    TESTING = True
    DEBUG = True
    DB_NAME = os.getenv('TEST_DB_NAME', 'road_dam_db')


class ProductionConfig(Config):
    DEBUG = False


config_by_name = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
