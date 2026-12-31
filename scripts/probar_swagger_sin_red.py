"""E2E opcional: Swagger local carga y ejecuta /health sin peticiones externas.

Instalar playwright y Chromium ANTES del corte. No usa datos o claves reales.
"""
import asyncio
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


async def main():
    from playwright.async_api import async_playwright

    with tempfile.TemporaryDirectory(prefix="ligamx-swagger-") as directory:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        origin = f"http://127.0.0.1:{port}"
        env = {**os.environ, "DATABASE_URL": f"sqlite:///{directory}/demo.db",
               "LIGAMX_DATA_MODE": "synthetic", "RUN_SCHEDULER": "false", "RATE_LIMIT_ENABLED": "false"}
        with open(Path(directory) / "uvicorn.log", "w") as log:
            server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app",
                "--host", "127.0.0.1", "--port", str(port)], cwd=ROOT, env=env, stdout=log, stderr=log)
            try:
                for _ in range(100):
                    try:
                        with urlopen(origin + "/health", timeout=1) as response:
                            if response.status == 200:
                                break
                    except OSError:
                        pass
                    await asyncio.sleep(0.1)
                else:
                    raise RuntimeError("Uvicorn no inició con la SQLite propia")
                async with async_playwright() as pw:
                    browser = await pw.chromium.launch()
                    context = await browser.new_context()
                    external = []

                    async def local_only(route):
                        if route.request.url.startswith((origin + "/", "data:")):
                            await route.continue_()
                        else:
                            external.append(route.request.url)
                            await route.abort()

                    await context.route("**/*", local_only)
                    page = await context.new_page()
                    await page.goto(origin + "/docs")
                    await page.get_by_text("MODO SINTÉTICO:", exact=False).wait_for()
                    block = page.locator(".opblock").filter(has=page.locator('.opblock-summary-path[data-path="/health"]'))
                    await block.locator(".opblock-summary").click()
                    await block.get_by_role("button", name="Try it out").click()
                    await block.get_by_role("button", name="Execute", exact=True).click()
                    await block.locator(".live-responses-table").wait_for()
                    assert '"data_source": "synthetic"' in await block.inner_text()
                    assert (await block.locator(".live-responses-table tbody .response-col_status").inner_text()).strip().startswith("200")
                    assert external == [], f"Peticiones externas: {external}"
                    print("Swagger offline: carga, Try it out y /health 200 sintético; 0 peticiones externas")
                    await browser.close()
            finally:
                server.terminate()
                server.wait(timeout=10)


if __name__ == "__main__":
    asyncio.run(main())
