"""Registro dos Blueprints de rotas."""


def register_blueprints(app):
    from toolhub.routes import api, image, pages, pdf, qr, video, youtube

    for module in (pages, api, pdf, image, video, youtube, qr):
        app.register_blueprint(module.bp)
