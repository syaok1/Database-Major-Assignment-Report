"""
Flask 应用工厂
"""
from flask import Flask
from .config import Config
from .db import init_pool


def create_app():
    app = Flask(__name__,
                template_folder='templates',
                static_folder='static')
    app.config.from_object(Config)

    # 初始化数据库连接池
    init_pool(app)

    # 注册 blueprint
    from .routes.auth_routes    import bp as auth_bp
    from .routes.main_routes    import bp as main_bp
    from .routes.topic_routes   import bp as topic_bp
    from .routes.opening_routes import bp as opening_bp
    from .routes.midterm_routes import bp as midterm_bp
    from .routes.thesis_routes  import bp as thesis_bp
    from .routes.defense_routes import bp as defense_bp
    from .routes.stats_routes   import bp as stats_bp
    from .routes.account_routes import bp as account_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(topic_bp)
    app.register_blueprint(opening_bp)
    app.register_blueprint(midterm_bp)
    app.register_blueprint(thesis_bp)
    app.register_blueprint(defense_bp)
    app.register_blueprint(stats_bp)
    app.register_blueprint(account_bp)

    return app
