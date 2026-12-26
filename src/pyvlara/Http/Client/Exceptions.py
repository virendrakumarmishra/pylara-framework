class ConnectionException(Exception):
    """Raised when a network or connection error occurs during an HTTP request."""


class RequestException(Exception):
    """Raised when an HTTP response has a 4xx or 5xx error status."""

    def __init__(self, response, message: str | None = None):
        self.response = response
        super().__init__(message or f"HTTP request returned status code {response.status()}.")
