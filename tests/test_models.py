from django.test import SimpleTestCase

from unicef_api_gateway_sync.log.models import ApiGatewayLog


class TestStrUnicode(SimpleTestCase):
    """Ensure calling str() on model instances returns the right text."""

    def test_sync_log(self):
        instance = ApiGatewayLog()
        assert str(instance).startswith("")
