import httpx
from dataclasses import dataclass


DISCOGS_BASE = "https://api.discogs.com"


@dataclass
class Release:
    discogs_id: int
    artist: str
    title: str
    year: int | None
    formats: list[str]
    genres: list[str]
    notes: str | None


class DiscogsClient:
    def __init__(self, token: str, username: str):
        self.username = username
        self.headers = {
            "Authorization": f"Discogs token={token}",
            "User-Agent": "soulseek-autodl/1.0",
        }

    def get_wantlist(self) -> list[Release]:
        releases = []
        page = 1

        while True:
            resp = httpx.get(
                f"{DISCOGS_BASE}/users/{self.username}/wants",
                headers=self.headers,
                params={"per_page": 100, "page": page},
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json()

            for item in data.get("wants", []):
                info = item.get("basic_information", {})
                artists = info.get("artists", [])
                artist_name = " & ".join(a["name"] for a in artists) if artists else "Unknown"

                formats = [
                    f.get("name", "")
                    for f in info.get("formats", [])
                    if f.get("name")
                ]

                releases.append(Release(
                    discogs_id=item["id"],
                    artist=artist_name,
                    title=info.get("title", ""),
                    year=info.get("year") or None,
                    formats=formats,
                    genres=info.get("genres", []),
                    notes=item.get("notes") or None,
                ))

            pagination = data.get("pagination", {})
            if page >= pagination.get("pages", 1):
                break
            page += 1

        return releases
