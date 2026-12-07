from django.conf import settings

# Timeout settings defaults to 400 secods or 5 min
TIMEOUT = (
    settings.UNICEF_API_GATEWAY_REQUESTS_TIMEOUT if hasattr(settings, "UNICEF_API_GATEWAY_REQUESTS_TIMEOUT") else 400
)
UNICEF_API_GATEWAY_DATE_FORMAT = (
    settings.UNICEF_API_GATEWAY_DATE_FORMAT if hasattr(settings, "UNICEF_API_GATEWAY_DATE_FORMAT") else "%d-%b-%y"
)
