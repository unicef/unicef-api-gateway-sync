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

    def __init__(self, username=None, password=None, base_url=settings.UNICEF_API_GATEWAY_URL):
        self.base_url = base_url
        if username and password:
            self.auth = HTTPDigestAuth(username, password)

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

    def make_request(self, path):
        return requests.get(self.build_path(path), auth=getattr(self, "auth", ()), timeout=TIMEOUT)

    def call_command(self, command_type, **properties):
        payload = json.dumps({"type": command_type, "command": {"properties": properties}})

        return requests.post(
            self.build_path("command"),
            headers={"cache-control": "application/json"},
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
