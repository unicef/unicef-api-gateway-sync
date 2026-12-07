from django.test import override_settings, SimpleTestCase

import mock

from unicef_api_gateway_sync import utils
from unicef_api_gateway_sync.loaders import UNICEF_API_GATEWAY_NO_DATA_MESSAGE

FAUX_UNICEF_API_GATEWAY_URL = "https://api.example.com/foo.svc/"
FAUX_UNICEF_API_GATEWAY_TOKEN_URL = "https://login.example.com/token"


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


class TestGetAccessToken(SimpleTestCase):
    def test_returns_none_when_not_configured(self):
        assert utils.get_access_token() is None

    @override_settings(
        UNICEF_API_GATEWAY_CLIENT_ID="client-id",
        UNICEF_API_GATEWAY_CLIENT_SECRET="client-secret",
        UNICEF_API_GATEWAY_TOKEN_URL=FAUX_UNICEF_API_GATEWAY_TOKEN_URL,
    )
    @mock.patch("unicef_api_gateway_sync.client.requests.post")
    def test_fetches_token(self, mock_post):
        mock_response = mock.Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"access_token": "jwt-token"}
        mock_post.return_value = mock_response

        token = utils.get_access_token()

        assert token == "jwt-token"
        mock_post.assert_called_once_with(
            FAUX_UNICEF_API_GATEWAY_TOKEN_URL,
            data={
                "grant_type": "client_credentials",
                "client_id": "client-id",
                "client_secret": "client-secret",
            },
            timeout=400,
        )

    @override_settings(
        UNICEF_API_GATEWAY_CLIENT_ID="client-id",
        UNICEF_API_GATEWAY_CLIENT_SECRET="client-secret",
        UNICEF_API_GATEWAY_TOKEN_URL=FAUX_UNICEF_API_GATEWAY_TOKEN_URL,
    )
    @mock.patch("unicef_api_gateway_sync.client.requests.post")
    def test_ignores_error_status(self, mock_post):
        mock_response = mock.Mock()
        mock_response.status_code = 400
        mock_post.return_value = mock_response

        assert utils.get_access_token() is None

    @override_settings(
        UNICEF_API_GATEWAY_CLIENT_ID="client-id",
        UNICEF_API_GATEWAY_CLIENT_SECRET="client-secret",
        UNICEF_API_GATEWAY_TOKEN_URL=FAUX_UNICEF_API_GATEWAY_TOKEN_URL,
    )
    @mock.patch("unicef_api_gateway_sync.client.requests.post")
    def test_ignores_request_exception(self, mock_post):
        mock_post.side_effect = Exception("boom")

        assert utils.get_access_token() is None


class TestGetBaseHeaders(SimpleTestCase):
    def test_without_token(self):
        headers = utils.get_base_headers()
        assert headers["Content-Type"] == "application/json"
        assert "Authorization" not in headers

    @override_settings(
        UNICEF_API_GATEWAY_CLIENT_ID="client-id",
        UNICEF_API_GATEWAY_CLIENT_SECRET="client-secret",
        UNICEF_API_GATEWAY_TOKEN_URL=FAUX_UNICEF_API_GATEWAY_TOKEN_URL,
    )
    @mock.patch("unicef_api_gateway_sync.client.requests.post")
    def test_with_token(self, mock_post):
        mock_response = mock.Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"access_token": "jwt-token"}
        mock_post.return_value = mock_response

        headers = utils.get_base_headers()

        assert headers["Authorization"] == "Bearer jwt-token"
        assert headers["Content-Type"] == "application/json"
