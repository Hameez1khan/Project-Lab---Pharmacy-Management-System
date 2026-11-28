from django.utils import translation

class LocaleMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        language = request.session.get("language", "en")
        request.language = language if language in ("en", "hu", "ar") else "en"
        with translation.override(request.language):
            response = self.get_response(request)
        response["Content-Language"] = request.language
        response["Cache-Control"] = "no-store"
        return response
