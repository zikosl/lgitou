"""Start the API and the built web app, and call them through the web server.

    python -S scripts/smoke.py          (after "npm run build" in web/)

Checks the contract between the two, without mocks, on the local database. Only
status codes and counts are printed, never contents. Both servers are stopped at
the end.
"""

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API_PORT = 8765
WEB_PORT = 3765
# Any real picture will do.
PHOTO = ROOT / "web" / "public" / "icon-192.png"


def call(path: str, data: bytes | None = None):
    request = urllib.request.Request(
        f"http://127.0.0.1:{WEB_PORT}{path}",
        data=data,
        headers={"Content-Type": "image/png"} if data else {},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def wait_for(path: str) -> None:
    for _ in range(60):
        try:
            if call(path)[0] == 200:
                return
        except OSError:
            pass
        time.sleep(0.5)
    raise SystemExit(f"smoke: {path} never answered")


def stop(process: subprocess.Popen) -> None:
    if os.name == "nt":
        # npm starts children: end the whole tree.
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True
        )
    else:
        process.terminate()
    process.wait(timeout=15)


def main() -> int:
    npm = shutil.which("npm")
    if not npm or not (ROOT / "web" / ".next").is_dir():
        raise SystemExit("smoke: run npm ci and npm run build in web/ first")
    # No login: this checks the contract between the two servers, on this machine.
    environment = {
        **os.environ,
        "API_URL": f"http://127.0.0.1:{API_PORT}",
        "APP_ENV": "local",
        "ACCOUNTS": "off",
    }
    quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    processes = []
    try:
        processes.append(
            subprocess.Popen(
                [
                    sys.executable, "-S", str(ROOT / "scripts" / "venv_run.py"),
                    "uvicorn", "lguitou_api.main:app", "--host", "127.0.0.1",
                    "--port", str(API_PORT),
                ],
                cwd=ROOT, env=environment, **quiet,
            )
        )
        # The rewrite target is fixed at build time: build again for this port.
        subprocess.run(
            [npm, "run", "build"], cwd=ROOT / "web", env=environment, check=True, **quiet
        )
        processes.append(
            subprocess.Popen(
                [npm, "run", "start", "--", "-p", str(WEB_PORT)],
                cwd=ROOT / "web", env=environment, **quiet,
            )
        )
        wait_for("/ar")
        wait_for("/api/health")

        failures = 0
        status, body = call("/api/search/text?q=chanta")
        found = json.loads(body) if status == 200 else {}
        ok = status == 200 and {"best_tier", "groups", "offers_count"} <= set(found)
        failures += not ok
        print(f"search by name: {status}, offers={found.get('offers_count')}")

        status, body = call("/api/search/photo", PHOTO.read_bytes())
        code = json.loads(body).get("detail", {}).get("code") if status != 200 else None
        # Without model weights the API must say so, not crash.
        ok = status == 200 or (status, code) == (503, "photo_search_unavailable")
        failures += not ok
        print(f"search by photo: {status} {code or ''}".rstrip())

        status, _ = call("/api/offers/999999999")
        failures += status != 404
        print(f"unknown offer: {status}")

        status, body = call("/api/today")
        feed = json.loads(body) if status == 200 else {}
        failures += not (status == 200 and {"day", "groups"} <= set(feed))
        print(f"today: {status}, offers={feed.get('total_offers')}")
        failures += call("/ar/today")[0] != 200
    finally:
        for process in reversed(processes):
            stop(process)
        # Leave the build as the README expects it.
        subprocess.run([npm, "run", "build"], cwd=ROOT / "web", check=False, **quiet)
    print("smoke: ok" if not failures else f"smoke: {failures} check(s) failed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
