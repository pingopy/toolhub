"""Registro dos Blueprints de rotas."""


def register_blueprints(app):
    from toolhub.routes import api, image, pages, pdf, video, youtube

    for module in (pages, api, pdf, image, video, youtube):
        app.register_blueprint(module.bp)
