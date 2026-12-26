from pyvlara.Http.Client.HttpClient import HttpFactory


class Http:
    """Static facade for outbound HTTP requests and test fakes."""

    _factory = HttpFactory()

    @classmethod
    def base_url(cls, url: str):
        return cls._factory.base_url(url)

    @classmethod
    def with_headers(cls, headers: dict[str, str]):
        return cls._factory.with_headers(headers)

    @classmethod
    def with_token(cls, token: str, token_type: str = "Bearer"):
        return cls._factory.with_token(token, token_type=token_type)

    @classmethod
    def with_basic_auth(cls, username: str, password: str):
        return cls._factory.with_basic_auth(username, password)

    @classmethod
    def accept_json(cls):
        return cls._factory.accept_json()

    @classmethod
    def as_form(cls):
        return cls._factory.as_form()

    @classmethod
    def timeout(cls, seconds: float):
        return cls._factory.timeout(seconds)

    @classmethod
    def retry(cls, times: int, sleep_ms: int = 0):
        return cls._factory.retry(times, sleep_ms=sleep_ms)

    @classmethod
    def get(cls, url: str, params=None):
        return cls._factory.get(url, params=params)

    @classmethod
    def head(cls, url: str, params=None):
        return cls._factory.head(url, params=params)

    @classmethod
    def post(cls, url: str, data=None):
        return cls._factory.post(url, data=data)

    @classmethod
    def put(cls, url: str, data=None):
        return cls._factory.put(url, data=data)

    @classmethod
    def patch(cls, url: str, data=None):
        return cls._factory.patch(url, data=data)

    @classmethod
    def delete(cls, url: str, data=None):
        return cls._factory.delete(url, data=data)

    @classmethod
    def response(cls, body="", status: int = 200, headers=None):
        return cls._factory.response(body, status=status, headers=headers)

    @classmethod
    def fake(cls, stubs=None):
        return cls._factory.fake(stubs)

    @classmethod
    def clear_fakes(cls) -> None:
        cls._factory.clear_fakes()

    @classmethod
    def recorded(cls):
        return cls._factory.recorded()

    @classmethod
    def assert_sent(cls, callback) -> None:
        cls._factory.assert_sent(callback)
