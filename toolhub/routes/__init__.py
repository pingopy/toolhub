"""Registro dos Blueprints de rotas."""


def register_blueprints(app):
    from toolhub.routes import api, image, pages, pdf, pdf_translate, qr, video, youtube

    for module in (pages, api, pdf, pdf_translate, image, video, youtube, qr):
        app.register_blueprint(module.bp)
