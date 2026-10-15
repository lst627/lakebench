import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import socket
import urllib.request

from playwright.sync_api import sync_playwright


GAMES = {
    "the-lake": "https://www.newgrounds.com/portal/view/657107",
    "arles": "https://www.newgrounds.com/portal/view/659187",
    "seasons": "https://www.newgrounds.com/portal/view/657567",
    "harveys-box": "https://www.newgrounds.com/portal/view/660098",
}


def infrastructure_ready(report):
    return (
        "browser_error" not in report
        and report["network"].get("openrouter", {}).get("reachable", False)
        and any(game.get("http_status") == 200 and "screenshot" in game for game in report["games"])
    )


def main():
    parser = argparse.ArgumentParser(description="Credential-free remote browser and network preflight")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    report = {"started_at": datetime.now(timezone.utc).isoformat(), "host": socket.gethostname(),
              "paid_calls": 0, "games": [], "network": {}}
    for name, url in {"openrouter": "https://openrouter.ai/api/v1/models",
                      "game_page": GAMES["the-lake"]}.items():
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                report["network"][name] = {"status": response.status, "reachable": True}
        except Exception as error:
            report["network"][name] = {"reachable": False, "error": str(error)}
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            report["browser_version"] = browser.version
            for slug, url in GAMES.items():
                context = browser.new_context(viewport={"width": 1280, "height": 900})
                page = context.new_page()
                game = {"id": slug, "url": url, "playability_verified": False}
                try:
                    response = page.goto(url, wait_until="domcontentloaded", timeout=60000)
                    page.wait_for_timeout(10000)
                    game.update(http_status=response.status if response else None, title=page.title(),
                                screenshot=f"{slug}-page.png")
                    page.screenshot(path=str(args.output / game["screenshot"]))
                except Exception as error:
                    game["error"] = str(error)
                finally:
                    context.close()
                report["games"].append(game)
            browser.close()
    except Exception as error:
        report["browser_error"] = str(error)
    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    report["infrastructure_ready"] = infrastructure_ready(report)
    report["game_http_warnings"] = [{"id": game["id"], "http_status": game.get("http_status")}
                                    for game in report["games"] if game.get("http_status") != 200]
    (args.output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2), flush=True)
    if not report["infrastructure_ready"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
