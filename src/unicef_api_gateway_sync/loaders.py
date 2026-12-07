import json
import logging
from urllib.parse import urlencode

from django.conf import settings

import requests

from unicef_api_gateway_sync.client import ApiGatewayClient
from unicef_api_gateway_sync.exceptions import ApiGatewayException
from unicef_api_gateway_sync.settings import TIMEOUT

logger = logging.getLogger(__name__)

UNICEF_API_GATEWAY_NO_DATA_MESSAGE = "No Data Available"


class ApiGatewayDataLoader:
    """Base class for Data Loading."""

    def __init__(self, endpoint, detail=None, **kwargs):
        self.URL = kwargs.get("url", settings.UNICEF_API_GATEWAY_URL)
        self.set_headers(kwargs.get("headers", ()))
        querystring = urlencode(kwargs)
        self.set_url(endpoint, detail, querystring)

    def set_url(self, endpoint, detail, querystring):
        separator = "" if self.URL.endswith("/") else "/"

        self.url = f"{self.URL}{separator}{endpoint}"
        if detail:
            self.url += f"/{detail}"
        if querystring:
            self.url += f"/?{querystring}"
        logger.info(f"About to get data from {self.url}")

    def set_headers(self, headers):
        self.headers = ApiGatewayClient.get_base_headers()
        if headers:
            for header_name, header_value in headers:
                self.headers[header_name] = header_value

    def get(self):
        response = requests.get(self.url, headers=self.headers, timeout=TIMEOUT)

        if response.status_code != 200:
            raise ApiGatewayException(f"Load data failed! Http code: {response.status_code}")
        json_response = response.json()
        if json_response == UNICEF_API_GATEWAY_NO_DATA_MESSAGE:
            return []

        return json_response


class FileDataLoader:
    """Loader to read json file instead of REST API."""

    def __init__(self, filename, detail=None, **kwargs):
        self.filename = filename
        self.detail = detail

    def get(self):
        return json.load(open(self.filename))
