"""The company's Google Sheet, a one-way copy for reporting. Never logs the key."""

import json
from typing import Annotated, Any, Protocol
from urllib.parse import quote

from fastapi import Depends
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account

from app.core.config import get_settings

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
API = "https://sheets.googleapis.com/v4/spreadsheets"
TIMEOUT_SECONDS = 15


class SheetsError(Exception):
    """Why the Sheet was not written. Admins see the message, so it holds no secrets."""


class Sheets(Protocol):
    def upsert(self, tab: str, header: list[str], rows: list[list[Any]]) -> None:
        """Write rows by the ID in their first column: replace those there, append the rest."""


def _range(tab: str, cells: str) -> str:
    return f"'{tab}'!{cells}"


class GoogleSheets:
    def __init__(self, key_json: str, sheet_id: str) -> None:
        self._key_json = key_json
        self._url = f"{API}/{quote(sheet_id, safe='')}"
        self._http: Any = None
        self._tabs: set[str] | None = None

    def _session(self) -> Any:
        if self._http is None:
            try:
                credentials = service_account.Credentials.from_service_account_info(
                    json.loads(self._key_json), scopes=SCOPES
                )
            except (ValueError, KeyError, TypeError, AttributeError):
                raise SheetsError(
                    "GOOGLE_SERVICE_ACCOUNT_JSON is not a service account key."
                ) from None
            self._http = AuthorizedSession(credentials)
        return self._http

    def _call(self, method: str, path: str, **options: Any) -> dict[str, Any]:
        http = self._session()
        try:
            response = http.request(method, self._url + path, timeout=TIMEOUT_SECONDS, **options)
        except RefreshError:
            raise SheetsError("Google refused the service account key.") from None
        except Exception as error:
            raise SheetsError(f"Google could not be reached ({type(error).__name__}).") from None
        if not response.ok:
            try:
                detail = response.json()["error"]["message"]
            except (ValueError, KeyError, TypeError):
                detail = "no detail"
            raise SheetsError(f"Google answered {response.status_code}: {detail}")
        return response.json()

    def _ensure_tab(self, tab: str) -> None:
        if self._tabs is None:
            found = self._call("GET", "", params={"fields": "sheets.properties.title"})
            self._tabs = {sheet["properties"]["title"] for sheet in found.get("sheets", [])}
        if tab not in self._tabs:
            add = {"addSheet": {"properties": {"title": tab}}}
            self._call("POST", ":batchUpdate", json={"requests": [add]})
            self._tabs.add(tab)

    def upsert(self, tab: str, header: list[str], rows: list[list[Any]]) -> None:
        self._ensure_tab(tab)
        # The header and the ID column, as stored rather than as displayed.
        raw = {"valueRenderOption": "UNFORMATTED_VALUE"}
        first = self._call("GET", f"/values/{quote(_range(tab, '1:1'), safe='')}", params=raw)
        column = self._call("GET", f"/values/{quote(_range(tab, 'A:A'), safe='')}", params=raw)
        positions = {
            str(cells[0]): number
            for number, cells in enumerate(column.get("values", []), start=1)
            if cells
        }

        writes = []
        if first.get("values", [[]])[0] != header:
            writes.append({"range": _range(tab, "A1"), "values": [header]})
        new = []
        for row in rows:
            number = positions.get(str(row[0]))
            if number is None:
                new.append(row)
            else:
                writes.append({"range": _range(tab, f"A{number}"), "values": [row]})
        # RAW stores text as it is, so nothing is ever run as a formula.
        if writes:
            self._call(
                "POST", "/values:batchUpdate", json={"valueInputOption": "RAW", "data": writes}
            )
        if new:
            self._call(
                "POST",
                f"/values/{quote(_range(tab, 'A1'), safe='')}:append",
                params={"valueInputOption": "RAW", "insertDataOption": "INSERT_ROWS"},
                json={"values": new},
            )


def get_sheets() -> Sheets | None:
    """None until both Google settings are filled in."""
    settings = get_settings()
    key = settings.google_service_account_json
    if key is None or not key.get_secret_value() or not settings.google_sheet_id:
        return None
    return GoogleSheets(key.get_secret_value(), settings.google_sheet_id)


SheetsDep = Annotated[Sheets | None, Depends(get_sheets)]
