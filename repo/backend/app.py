"""Flask Application Factory — Central wiring point for DormSafe."""
import os
from flask import Flask, g, request, render_template
from sqlalchemy import event

from backend.config.settings import Config, TestConfig
from backend.extensions import db
from backend.logging import setup_logging, get_logger


def create_app(config=None):
    app = Flask(
        __name__,
        template_folder='templates',
        static_folder='static'
    )

    if config is None:
        app.config.from_object(Config)
    elif isinstance(config, type):
        app.config.from_object(config)
    else:
        app.config.from_object(config)

    setup_logging(app.config.get('LOG_LEVEL', 'INFO'))
    logger = get_logger('app')

    db.init_app(app)

    with app.app_context():
        @event.listens_for(db.engine, "connect")
        def _set_sqlite_pragmas(dbapi_conn, connection_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    _register_blueprints(app)
    _register_error_handlers(app)
    _register_before_request(app)
    _register_context_processors(app)

    logger.info('[app][init] DormSafe application initialized')
    return app


def _register_blueprints(app):
    from backend.blueprints.auth_bp import auth_bp
    from backend.blueprints.dashboard_bp import dashboard_bp
    from backend.blueprints.admin_bp import admin_bp
    from backend.blueprints.inspection_bp import inspection_bp
    from backend.blueprints.rollcall_bp import rollcall_bp
    from backend.blueprints.remediation_bp import remediation_bp
    from backend.blueprints.club_bp import club_bp
    from backend.blueprints.member_bp import member_bp
    from backend.blueprints.risk_bp import risk_bp
    from backend.blueprints.finance_bp import finance_bp
    from backend.blueprints.import_bp import import_bp
    from backend.blueprints.report_bp import report_bp
    from backend.blueprints.platform_bp import platform_bp

    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(dashboard_bp, url_prefix='/')
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(inspection_bp, url_prefix='/inspections')
    app.register_blueprint(rollcall_bp, url_prefix='/rollcall')
    app.register_blueprint(remediation_bp, url_prefix='/remediation')
    app.register_blueprint(club_bp, url_prefix='/clubs')
    app.register_blueprint(member_bp, url_prefix='/members')
    app.register_blueprint(risk_bp, url_prefix='/risk')
    app.register_blueprint(finance_bp, url_prefix='/finance')
    app.register_blueprint(import_bp, url_prefix='/import')
    app.register_blueprint(report_bp, url_prefix='/reports')
    app.register_blueprint(platform_bp, url_prefix='/platform')


def _register_error_handlers(app):
    from backend.utils.htmx import is_htmx_request

    @app.errorhandler(404)
    def not_found(e):
        if is_htmx_request():
            return render_template('components/_forbidden.html',
                                   reason='Page not found.'), 404
        return render_template('auth/error.html', code=404,
                               message='Page not found.'), 404

    @app.errorhandler(403)
    def forbidden(e):
        if is_htmx_request():
            return render_template('components/_forbidden.html',
                                   reason='Access denied.'), 403
        return render_template('auth/error.html', code=403,
                               message='Access denied.'), 403

    @app.errorhandler(500)
    def server_error(e):
        logger = get_logger('app')
        logger.error(f'[app][error] Internal server error: {e}')
        if is_htmx_request():
            return render_template('components/_forbidden.html',
                                   reason='An internal error occurred.'), 500
        return render_template('auth/error.html', code=500,
                               message='An internal error occurred.'), 500


def _register_before_request(app):
    from backend.services.session_service import validate_session

    @app.before_request
    def load_session():
        g.current_user = None
        g.tenant_id = None
        g.session_token = None

        if request.endpoint and request.endpoint.startswith('static'):
            return

        token = request.cookies.get('session_token')
        if token:
            user, session = validate_session(token)
            if user:
                g.current_user = user
                g.tenant_id = user.tenant_id
                g.session_token = token
                g.user_session = session


def _register_context_processors(app):
    @app.context_processor
    def inject_globals():
        from backend.services.permission_service import check_permission
        return {
            'current_user': g.get('current_user'),
            'has_permission': lambda codename: check_permission(
                g.get('current_user'), codename).allowed if g.get('current_user') else False,
        }
