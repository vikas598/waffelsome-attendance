"""The Google Sheets client, against a stand-in for Google's answers."""

from typing import Any
from urllib.parse import unquote

import pytest

from app.services.sheets import GoogleSheets, SheetsError


class Answer:
    def __init__(self, body: dict, status: int = 200) -> None:
        self.body, self.status_code, self.ok = body, status, status < 400

    def json(self) -> dict:
        return self.body


class Google:
    def __init__(self, tabs: list[str], values: dict[str, list]) -> None:
        self.tabs, self.values = tabs, values
        self.sent: list[tuple[str, dict]] = []

    def request(self, method: str, url: str, **options: Any) -> Answer:
        path = unquote(url.split("/test-sheet", 1)[1])
        if method == "POST":
            self.sent.append((path, options["json"]))
            return Answer({})
        if path == "":
            return Answer({"sheets": [{"properties": {"title": tab}} for tab in self.tabs]})
        cells = self.values.get(path.removeprefix("/values/"))
        return Answer({"values": cells} if cells else {})


def client(google: Google) -> GoogleSheets:
    sheets = GoogleSheets("{}", "test-sheet")
    sheets._http = google
    return sheets


def test_a_missing_tab_and_header_are_created_and_rows_appended() -> None:
    google = Google(["Sheet1"], {})

    client(google).upsert("Outlets", ["ID", "Name"], [[1, "=HYPERLINK(0)"]])

    paths = [path for path, _ in google.sent]
    assert paths == [":batchUpdate", "/values:batchUpdate", "/values/'Outlets'!A1:append"]
    # RAW keeps a name that looks like a formula as plain text.
    assert google.sent[1][1] == {
        "valueInputOption": "RAW",
        "data": [{"range": "'Outlets'!A1", "values": [["ID", "Name"]]}],
    }
    assert google.sent[2][1] == {"values": [[1, "=HYPERLINK(0)"]]}


def test_a_row_already_there_is_replaced_in_place() -> None:
    google = Google(
        ["Outlets"],
        {"'Outlets'!1:1": [["ID", "Name"]], "'Outlets'!A:A": [["ID"], [7], [], [9]]},
    )

    client(google).upsert("Outlets", ["ID", "Name"], [[9, "New name"], [11, "Another"]])

    assert google.sent[0][1]["data"] == [{"range": "'Outlets'!A4", "values": [[9, "New name"]]}]
    assert google.sent[1][1] == {"values": [[11, "Another"]]}


def test_a_refusal_is_reported_in_words_an_admin_can_act_on() -> None:
    class Refusing:
        def request(self, *args: Any, **options: Any) -> Answer:
            return Answer({"error": {"message": "The caller does not have permission"}}, 403)

    with pytest.raises(SheetsError, match="403: The caller does not have permission"):
        client(Refusing()).upsert("Outlets", ["ID"], [[1]])


def test_a_key_that_is_not_a_key_is_named_without_being_shown() -> None:
    with pytest.raises(SheetsError) as refused:
        GoogleSheets("not json: secret-text", "test-sheet").upsert("Outlets", ["ID"], [[1]])

    assert str(refused.value) == "GOOGLE_SERVICE_ACCOUNT_JSON is not a service account key."
