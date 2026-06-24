import ipaddress
import socket
from typing import Any
from urllib.parse import urlparse


def validate_url_ssrf(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Only http/https URLs allowed")
    host = parsed.hostname
    if not host:
        raise ValueError("Invalid URL")
    blocked = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}
    if host.lower() in blocked or host.endswith(".local"):
        raise ValueError("Local URLs are not allowed")
    try:
        for info in socket.getaddrinfo(host, None):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                raise ValueError("Private network URLs are not allowed")
    except socket.gaierror:
        pass


async def run_url_scan(url: str) -> dict[str, Any]:
    validate_url_ssrf(url)
    from playwright.async_api import async_playwright

    console_events: list[dict] = []
    network_failures: list[dict] = []
    slow_resources: list[dict] = []
    broken_assets: list[dict] = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        start = None

        def on_console(msg):
            if msg.type in ("error", "warning"):
                console_events.append({"type": msg.type, "text": msg.text})

        page.on("console", on_console)

        async def on_response(response):
            nonlocal start
            if start and response.request.resource_type in ("image", "font", "stylesheet"):
                if response.status >= 400:
                    broken_assets.append(
                        {"url": response.url, "status": response.status, "type": response.request.resource_type}
                    )

        page.on("response", on_response)

        async def on_request_failed(request):
            network_failures.append(
                {"url": request.url, "method": request.method, "failure": request.failure}
            )

        page.on("requestfailed", on_request_failed)

        import time

        start = time.time()
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        except Exception as e:
            await browser.close()
            return {
                "url": url,
                "error": str(e),
                "console_errors": console_events,
                "network_failures": network_failures,
                "broken_assets": broken_assets,
                "lighthouse_placeholder": True,
            }

        load_time = time.time() - start
        title = await page.title()

        for req in page.context.requests if hasattr(page.context, "requests") else []:
            pass

        await browser.close()

    return {
        "url": url,
        "title": title,
        "load_time_seconds": round(load_time, 2),
        "console_errors": console_events[:50],
        "network_failures": network_failures[:50],
        "broken_assets": broken_assets[:30],
        "slow_resources": slow_resources[:20],
        "performance": {
            "dom_content_loaded": round(load_time, 2),
            "note": "Full Lighthouse audit available in a future release",
        },
        "accessibility_note": "axe-core audit available in a future release",
        "seo_note": "SEO deep scan available in a future release",
    }
