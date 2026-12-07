import argparse
import json
import logging
import os
from urllib.parse import urljoin

from django.conf import settings

import requests
from requests.auth import HTTPDigestAuth

from unicef_api_gateway_sync.settings import TIMEOUT

logger = logging.getLogger(__name__)


class ApiGatewayClient:
    """Client to Synchronize with UNICEF API Gateway."""

    base_headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Ocp-Apim-Subscription-Key": settings.UNICEF_API_GATEWAY_SUB_KEY,
    }

    def __init__(self, username=None, password=None, base_url=settings.UNICEF_API_GATEWAY_URL):
        self.base_url = base_url
        if username and password:
            self.auth = HTTPDigestAuth(username, password)

    @staticmethod
    def get_access_token():
        client_id = getattr(settings, "UNICEF_API_GATEWAY_CLIENT_ID", None)
        client_secret = getattr(settings, "UNICEF_API_GATEWAY_CLIENT_SECRET", None)
        token_url = getattr(settings, "UNICEF_API_GATEWAY_TOKEN_URL", None)
        if not all([client_id, client_secret, token_url]):
            return None

        try:
            resp = requests.post(
                token_url,
                data={
                    "grant_type": "client_credentials",
                    "client_id": client_id,
                    "client_secret": client_secret,
                },
                timeout=TIMEOUT,
            )
            if resp.status_code != 200:
                logger.warning("Failed to fetch UNICEF API Gateway token, status %s", resp.status_code)
                return None
            payload = resp.json()
            token = payload.get("access_token") or payload.get("accessToken") or payload.get("token")
            if not token:
                logger.warning("UNICEF API Gateway token response did not contain an access token")
                return None
            return token
        except Exception:  # noqa: BLE001
            logger.warning("Failed to fetch UNICEF API Gateway token", exc_info=True)
            return None

    @classmethod
    def get_base_headers(cls):
        headers = cls.base_headers.copy()
        token = cls.get_access_token()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    @classmethod
    def get_data(cls, endpoint, data=None):
        separator = "" if settings.UNICEF_API_GATEWAY_URL.endswith("/") else "/"

        if not data:
            data = {}

        url = f"{settings.UNICEF_API_GATEWAY_URL}{separator}{endpoint}".format(**data)

        resp = requests.get(url, headers=cls.get_base_headers(), timeout=TIMEOUT)
        if resp.status_code != 200:
            return False, f"Loading data from UNICEF API Gateway Failed, status {resp.status_code}"
        try:
            result = resp.json()
        except ValueError:
            return (
                False,
                f"Loading data from UNICEF API Gateway Failed, no valid response returned for data: {data}",
            )
        return True, result

    def build_path(self, path=None):
        """Build the full path to the service.

        Args:
            path (string): The part of the path you want to append to the base url.

        Returns:
            A string containing the full path to the endpoint.
            e.g if the base_url was "http://woo.com" and the path was
            "databases" it would return "http://woo.com/databases/"

        """
        if path is None:
            return self.base_url
        return urljoin(
            self.base_url,
            os.path.normpath(path),
        )

    def _auth_headers(self, extra=None):
        headers = {}
        token = self.get_access_token()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if extra:
            headers.update(extra)
        return headers

    def make_request(self, path):
        return requests.get(
            self.build_path(path),
            headers=self._auth_headers(),
            auth=getattr(self, "auth", ()),
            timeout=TIMEOUT,
        )

    def call_command(self, command_type, **properties):
        payload = json.dumps({"type": command_type, "command": {"properties": properties}})

        return requests.post(
            self.build_path("command"),
            headers=self._auth_headers({"cache-control": "application/json"}),
            auth=getattr(self, "auth", ()),
            data=payload,
            timeout=TIMEOUT,
        )


def main():
    """Run command line interface."""
    parser = argparse.ArgumentParser(description="UNICEF API Gateway Python Client")

    parser.add_argument(
        "-U",
        "--username",
        type=str,
        default="",
        help="Optional username for authentication",
    )
    parser.add_argument(
        "-P",
        "--password",
        type=str,
        default="",
        help="Optional password for authentication",
    )

    args = parser.parse_args()
    ApiGatewayClient(username=args.username, password=args.password)


if __name__ == "__main__":  # pragma: no cover
    main()
