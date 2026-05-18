import time
import httpx
from dataclasses import dataclass


@dataclass
class SearchFile:
    filename: str
    size: int
    bit_rate: int | None
    bit_depth: int | None
    sample_rate: int | None
    length: int | None   # segundos


@dataclass
class SearchResponse:
    username: str
    upload_speed: int
    queue_length: int
    files: list[SearchFile]


class SlskdClient:
    def __init__(self, url: str, username: str, password: str):
        self.base = url.rstrip("/")
        self._username = username
        self._password = password
        self._token: str | None = None
        self.client = httpx.Client(timeout=30)

    def _auth_headers(self) -> dict:
        if not self._token:
            self._login()
        return {"Authorization": f"Bearer {self._token}"}

    def _login(self):
        resp = self.client.post(
            f"{self.base}/api/v0/session",
            json={"username": self._username, "password": self._password},
        )
        resp.raise_for_status()
        self._token = resp.json()["token"]

    def search(self, query: str, timeout_seconds: int = 25, response_limit: int = 100) -> list[SearchResponse]:
        resp = self.client.post(
            f"{self.base}/api/v0/searches",
            headers=self._auth_headers(),
            json={
                "searchText": query,
                "searchTimeout": timeout_seconds,
                "responseLimit": response_limit,
                "filterResponses": True,
                "minimumPeerUploadSpeed": 0,
            },
        )
        resp.raise_for_status()
        search_id = resp.json()["id"]

        # aguarda o search completar (polling)
        # o estado pode ser composto, ex: "Completed, TimedOut"
        deadline = time.time() + timeout_seconds + 10
        while time.time() < deadline:
            status_resp = self.client.get(
                f"{self.base}/api/v0/searches/{search_id}",
                headers=self._auth_headers(),
                params={"includeResponses": False},
            )
            status_resp.raise_for_status()
            state = status_resp.json().get("state", "")
            if any(s in state for s in ("Completed", "Cancelled", "TimedOut")):
                break
            time.sleep(2)

        responses_resp = self.client.get(
            f"{self.base}/api/v0/searches/{search_id}/responses",
            headers=self._auth_headers(),
        )
        responses_resp.raise_for_status()

        # limpa o search do slskd
        self.client.delete(
            f"{self.base}/api/v0/searches/{search_id}",
            headers=self._auth_headers(),
        )

        return self._parse_responses(responses_resp.json())

    def _parse_responses(self, raw: list) -> list[SearchResponse]:
        results = []
        for r in raw:
            files = []
            for f in r.get("files", []):
                attrs = {a["name"]: a.get("value") for a in f.get("attributes", [])}
                files.append(SearchFile(
                    filename=f.get("filename", ""),
                    size=f.get("size", 0),
                    bit_rate=attrs.get("BitRate"),
                    bit_depth=attrs.get("BitDepth"),
                    sample_rate=attrs.get("SampleRate"),
                    length=attrs.get("Length"),
                ))
            results.append(SearchResponse(
                username=r.get("username", ""),
                upload_speed=r.get("uploadSpeed", 0),
                queue_length=r.get("queueLength", 0),
                files=files,
            ))
        return results

    def download(self, username: str, files: list[SearchFile]) -> bool:
        payload = [{"filename": f.filename, "size": f.size} for f in files]
        resp = self.client.post(
            f"{self.base}/api/v0/transfers/downloads/{username}",
            headers=self._auth_headers(),
            json=payload,
        )
        return resp.status_code == 201

    def get_downloads(self) -> list[dict]:
        resp = self.client.get(
            f"{self.base}/api/v0/transfers/downloads",
            headers=self._auth_headers(),
        )
        resp.raise_for_status()
        return resp.json()

    def close(self):
        self.client.close()
