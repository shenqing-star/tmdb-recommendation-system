import os


class Config:
    # 基础配置
    SECRET_KEY = os.environ.get('SECRET_KEY')
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
                              'mysql+pymysql://root:@localhost/tmdb_movies'
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # 安全配置
    ADMIN_LOGIN_ATTEMPTS_LIMIT = 5
    PASSWORD_RESET_TIMEOUT = 3600  # 1小时

    # 推荐系统参数
    RECOMMENDER_SIMILARITY_WEIGHT = 0.6
    RECOMMENDER_POPULARITY_WEIGHT = 0.4

