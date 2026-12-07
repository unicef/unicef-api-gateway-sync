from django.apps import apps
from django.conf import settings


def get_api_gateway_logger_domain_model():
    get_model = apps.get_model
    return get_model(settings.UNICEF_API_GATEWAY_LOGGER_MODEL)


def comp_decimals(y, x):
    def isclose(a, b, rel_tol=1e-09, abs_tol=0.0):
        return abs(a - b) <= max(rel_tol * max(abs(a), abs(b)), abs_tol)

    return isclose(float(x), float(y))
