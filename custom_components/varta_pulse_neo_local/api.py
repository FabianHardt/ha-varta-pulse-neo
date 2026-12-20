"""Read-only client for the JSON API behind the pulse neo web interface."""

from __future__ import annotations

from typing import Any

import aiohttp


class WebApiError(Exception):
    """The web API could not be reached or returned garbage."""


class WebApiAuthError(WebApiError):
    """Username or password were rejected."""


class WebApiClient:
    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        username: str | None = None,
        password: str | None = None,
    ) -> None:
        self._session = session
        self._base = f"https://{host}/"
        self._username = username
        self._password = password

    @property
    def has_credentials(self) -> bool:
        return bool(self._username and self._password)

    async def login(self) -> None:
        form = aiohttp.FormData({"username": self._username, "password": self._password})
        try:
            async with self._session.post(self._base + "cgi/login", data=form, ssl=False) as resp:
                if resp.status in (401, 403, 423):
                    raise WebApiAuthError(f"Login rejected ({resp.status})")
                resp.raise_for_status()
        except aiohttp.ClientError as err:
            raise WebApiError(f"Login failed: {err}") from err

    async def _get(self, path: str, *, retry: bool = True) -> Any:
        try:
            async with self._session.get(self._base + path, ssl=False) as resp:
                if resp.status in (401, 403) and retry and self.has_credentials:
                    await self.login()
                    return await self._get(path, retry=False)
                if resp.status in (401, 403):
                    raise WebApiAuthError(f"{path}: not authorized ({resp.status})")
                resp.raise_for_status()
                return await resp.json(content_type=None)
        except aiohttp.ClientError as err:
            raise WebApiError(f"{path}: {err}") from err
        except ValueError as err:
            raise WebApiError(f"{path}: invalid JSON") from err

    async def info(self) -> dict[str, Any]:
        return await self._get("cgi/info")

    async def data(self) -> dict[str, Any]:
        return await self._get("cgi/data")

    async def errors(self) -> dict[str, Any]:
        return await self._get("cgi/error")
