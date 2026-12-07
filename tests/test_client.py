import sys

from django.test import override_settings, SimpleTestCase

import mock
import responses

from unicef_api_gateway_sync import client
from unicef_api_gateway_sync.client import ApiGatewayClient, main
from unicef_api_gateway_sync.loaders import UNICEF_API_GATEWAY_NO_DATA_MESSAGE

FAUX_UNICEF_API_GATEWAY_URL = "https://api.example.com/foo.svc/"
FAUX_UNICEF_API_GATEWAY_TOKEN_URL = "https://login.example.com/token"


class TestApiGatewayClient(SimpleTestCase):
    def setUp(self):
        self.client = client.ApiGatewayClient()

    def test_init(self):
        c = client.ApiGatewayClient()
        assert c.base_url

    def test_init_auth(self):
        """Check that auth attribute if username and password provided"""
        c = client.ApiGatewayClient(username="test", password="123")
        assert c.base_url
        assert isinstance(c.auth, client.HTTPDigestAuth)

    def test_build_path_none(self):
        """If no path provided, use base_url attribute"""
        path = self.client.build_path()
        assert path == self.client.base_url

    def test_build_path(self):
        path = self.client.build_path("api")
        assert path == "{}/api".format(self.client.base_url)

    @responses.activate
    def test_make_request(self):
        c = client.ApiGatewayClient(username="test", password="123")
        path = ""
        responses.add(
            responses.GET,
            "https://api.example.com",
            status=200,
            json={},
        )
        c.make_request(path)

    @responses.activate
    def test_call_command(self):
        c = client.ApiGatewayClient(username="test", password="123")
        command_type = ""
        responses.add(
            responses.POST,
            "https://api.example.com/command",
            status=200,
            json={},
        )
        c.call_command(command_type)

    def test_main(self):
        sys.argv[1:] = ["-U", "username", "-P", "password"]
        main()


class TestGetAccessToken(SimpleTestCase):
    def test_returns_none_when_not_configured(self):
        assert ApiGatewayClient.get_access_token() is None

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

        token = ApiGatewayClient.get_access_token()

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

        assert ApiGatewayClient.get_access_token() is None

    @override_settings(
        UNICEF_API_GATEWAY_CLIENT_ID="client-id",
        UNICEF_API_GATEWAY_CLIENT_SECRET="client-secret",
        UNICEF_API_GATEWAY_TOKEN_URL=FAUX_UNICEF_API_GATEWAY_TOKEN_URL,
    )
    @mock.patch("unicef_api_gateway_sync.client.requests.post")
    def test_ignores_request_exception(self, mock_post):
        mock_post.side_effect = Exception("boom")

        assert ApiGatewayClient.get_access_token() is None


class TestGetBaseHeaders(SimpleTestCase):
    def test_without_token(self):
        headers = ApiGatewayClient.get_base_headers()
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

        headers = ApiGatewayClient.get_base_headers()

        assert headers["Authorization"] == "Bearer jwt-token"
        assert headers["Content-Type"] == "application/json"


@override_settings(UNICEF_API_GATEWAY_URL=FAUX_UNICEF_API_GATEWAY_URL)
class TestGetData(SimpleTestCase):
    @mock.patch("unicef_api_gateway_sync.client.requests.get")
    def test_status_http_error(self, mock_requests):
        mock_response = mock.Mock()
        mock_response.status_code = 404

        mock_requests.return_value = mock_response
        status, reason = ApiGatewayClient.get_data("GetSomeStuff_JSON")

        assert not status
        assert reason == "Loading data from UNICEF API Gateway Failed, status {}".format(mock_response.status_code)

    @mock.patch("unicef_api_gateway_sync.client.requests.get")
    def test_invalid_request(self, mock_requests):
        mock_response = mock.Mock()
        mock_response.status_code = 200
        mock_response.json = mock.Mock(return_value=UNICEF_API_GATEWAY_NO_DATA_MESSAGE)

        data = {}
        mock_requests.return_value = mock_response
        status, reason = ApiGatewayClient.get_data("GetSomeStuff_JSON", data)
        assert status
        assert reason == UNICEF_API_GATEWAY_NO_DATA_MESSAGE

    @mock.patch("unicef_api_gateway_sync.client.requests.get")
    def test_status_http_ok(self, mock_requests):
        mock_response = mock.Mock()
        mock_response.status_code = 200
        res = {"v": 1}
        mock_response.json = mock.Mock(return_value=res)

        mock_requests.return_value = mock_response
        status, response = ApiGatewayClient.get_data("GetSomeStuff_JSON")

        assert status
        assert response == res
