import json
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request

CLIENT = 'MediaBrowser Client="jellyfin-tv.blood-Check", Device="Check", DeviceId="jellyfin-tv-check", Version="1"'


class Jellyfin:
    def __init__(self, base):
        self.base = base
        self.token = None
        self.user_id = None
        self.user = "check"
        self.password = secrets.token_urlsafe(24)

    def call(self, method, path, body=None, **query):
        url = self.base + path
        if query:
            url += "?" + urllib.parse.urlencode(query)
        authorization = (
            CLIENT if self.token is None else f'{CLIENT}, Token="{self.token}"'
        )
        data = None if body is None else json.dumps(body).encode()
        headers = {"Authorization": authorization, "Content-Type": "application/json"}
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read()
        return json.loads(raw) if raw else None

    def wait(self, check, what, seconds=180):
        deadline = time.monotonic() + seconds
        last = None
        while time.monotonic() < deadline:
            try:
                result = check()
                if result:
                    return result
                last = result
            except (urllib.error.URLError, ConnectionError, TimeoutError) as error:
                last = error
            time.sleep(1)
        raise TimeoutError(f"{what}: not reached after {seconds} s, last {last!r}")

    def set_up(self):
        self.wait(lambda: self.call("GET", "/Startup/Configuration"), "startup wizard")
        self.call(
            "POST",
            "/Startup/Configuration",
            {
                "UICulture": "en",
                "MetadataCountryCode": "US",
                "PreferredMetadataLanguage": "en",
            },
        )
        self.call("GET", "/Startup/User")
        self.call(
            "POST", "/Startup/User", {"Name": self.user, "Password": self.password}
        )
        self.call("POST", "/Startup/RemoteAccess", {"EnableRemoteAccess": True})
        self.call("POST", "/Startup/Complete")
        session = self.call(
            "POST",
            "/Users/AuthenticateByName",
            {"Username": self.user, "Pw": self.password},
        )
        self.token = session["AccessToken"]
        self.user_id = session["User"]["Id"]

    def allow_short_resume(self):
        configuration = self.call("GET", "/System/Configuration")
        configuration["MinResumeDurationSeconds"] = 1
        self.call("POST", "/System/Configuration", configuration)

    def add_library(self, name, kind, path, item_types):
        options = {
            "PathInfos": [{"Path": path}],
            "EnableInternetProviders": False,
            "TypeOptions": [
                {"Type": item_type, "MetadataFetchers": [], "ImageFetchers": []}
                for item_type in item_types
            ],
        }
        self.call(
            "POST",
            "/Library/VirtualFolders",
            {"LibraryOptions": options},
            name=name,
            collectionType=kind,
            refreshLibrary="false",
        )

    def items(self, item_type, **query):
        result = self.call(
            "GET",
            "/Items",
            userId=self.user_id,
            includeItemTypes=item_type,
            recursive="true",
            fields="MediaStreams,Overview",
            sortBy="SortName",
            **query,
        )
        return result["Items"]

    def scan(self, expected):
        self.call("POST", "/Library/Refresh")

        def complete():
            counts = {kind: len(self.items(kind)) for kind in expected}
            tasks = self.call("GET", "/ScheduledTasks")
            idle = all(
                task["State"] == "Idle"
                for task in tasks
                if task["Key"] == "RefreshLibrary"
            )
            return idle and counts == expected

        self.wait(complete, f"library scan ({expected})")
