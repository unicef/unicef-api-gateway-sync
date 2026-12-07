from django.contrib.admin.sites import AdminSite
from django.test import SimpleTestCase

from unicef_api_gateway_sync import admin
from unicef_api_gateway_sync.log.models import ApiGatewayLog


class TestApiGatewayAdmin(SimpleTestCase):
    def setUp(self):
        self.admin = admin.ApiGatewayLoggerAdmin(ApiGatewayLog, AdminSite())
        self.request = MockRequest()

    def test_has_add_permission(self):
        assert not self.admin.has_add_permission(self.request)


class MockRequest:
    pass
