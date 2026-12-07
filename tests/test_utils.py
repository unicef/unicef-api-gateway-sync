from django.test import SimpleTestCase

from unicef_api_gateway_sync import utils


class TestCompDecimals(SimpleTestCase):
    def test_not_equal(self):
        assert not utils.comp_decimals(0.2, 0.3)

    def test_equal(self):
        assert utils.comp_decimals(0.2, 0.2)
