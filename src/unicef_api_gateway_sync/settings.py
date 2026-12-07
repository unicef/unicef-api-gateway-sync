from django.conf import settings

# Timeout settings defaults to 400 secods or 5 min
TIMEOUT = (
    settings.UNICEF_API_GATEWAY_REQUESTS_TIMEOUT if hasattr(settings, "UNICEF_API_GATEWAY_REQUESTS_TIMEOUT") else 400
)
UNICEF_API_GATEWAY_DATE_FORMAT = (
    settings.UNICEF_API_GATEWAY_DATE_FORMAT if hasattr(settings, "UNICEF_API_GATEWAY_DATE_FORMAT") else "%d-%b-%y"
)

UNICEF_API_GATEWAY_CLIENT_ID = getattr(settings, "UNICEF_API_GATEWAY_CLIENT_ID", None)
UNICEF_API_GATEWAY_CLIENT_SECRET = getattr(settings, "UNICEF_API_GATEWAY_CLIENT_SECRET", None)
UNICEF_API_GATEWAY_TOKEN_URL = getattr(settings, "UNICEF_API_GATEWAY_TOKEN_URL", None)
