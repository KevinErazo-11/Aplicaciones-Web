from django.utils.cache import add_never_cache_headers


class FinancialNoCache:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path_info.startswith("/api/v1/finanzas/"):
            add_never_cache_headers(response)
        return response
