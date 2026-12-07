from django.test import override_settings, SimpleTestCase

import mock

from unicef_api_gateway_sync import utils
from unicef_api_gateway_sync.loaders import UNICEF_API_GATEWAY_NO_DATA_MESSAGE

FAUX_UNICEF_API_GATEWAY_URL = "https://api.example.com/foo.svc/"


@override_settings(UNICEF_API_GATEWAY_URL=FAUX_UNICEF_API_GATEWAY_URL)
class TestGetDataFromInsight(SimpleTestCase):
    @mock.patch("unicef_api_gateway_sync.utils.requests.get")
    def test_status_http_error(self, mock_requests):
        mock_response = mock.Mock()
        mock_response.status_code = 404

        mock_requests.return_value = mock_response
        status, reason = utils.get_data_from_insight("GetSomeStuff_JSON")

        assert not status
        assert reason == "Loading data from UNICEF API Gateway Failed, status {}".format(mock_response.status_code)

    @mock.patch("unicef_api_gateway_sync.utils.requests.get")
    def test_invalid_request(self, mock_requests):
        mock_response = mock.Mock()
        mock_response.status_code = 200
        mock_response.json = mock.Mock(return_value=UNICEF_API_GATEWAY_NO_DATA_MESSAGE)

        data = {}
        mock_requests.return_value = mock_response
        status, reason = utils.get_data_from_insight("GetSomeStuff_JSON", data)
        assert status
        assert reason == UNICEF_API_GATEWAY_NO_DATA_MESSAGE

    @mock.patch("unicef_api_gateway_sync.utils.requests.get")
    def test_status_http_ok(self, mock_requests):
        mock_response = mock.Mock()
        mock_response.status_code = 200
        res = {"v": 1}
        mock_response.json = mock.Mock(return_value=res)

        mock_requests.return_value = mock_response
        status, response = utils.get_data_from_insight("GetSomeStuff_JSON")

        assert status
        assert response == res


class TestCompDecimals(SimpleTestCase):
    def test_not_equal(self):
        assert not utils.comp_decimals(0.2, 0.3)

    def test_equal(self):
        assert utils.comp_decimals(0.2, 0.2)
