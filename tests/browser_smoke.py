"""Optional desktop-browser acceptance check. Loopback, throwaway profile, synthetic device."""
import os
import socket
import threading

import uvicorn
from playwright.sync_api import sync_playwright

from dashboard.server import DashboardServer


def main():
    issuer = object()
    app = DashboardServer(issuer=issuer)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1",0))
        port = listener.getsockname()[1]
        app.origin = f"http://127.0.0.1:{port}"
        pin = app.new_key(authority=issuer)
        server = uvicorn.Server(uvicorn.Config(app.app, access_log=False, log_level="error",
                                               proxy_headers=False))
        worker = threading.Thread(target=server.run,kwargs={"sockets":[listener]},daemon=True)
        worker.start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.environ.get("ULTRON_TEST_BROWSER"),
                                             chromium_sandbox=True)
                page = browser.new_page()
                errors = []
                page.on("pageerror",lambda e:errors.append(type(e).__name__))
                page.goto(app.origin+"/#pair="+pin)
                page.wait_for_selector("#net-status")
                page.wait_for_function("document.getElementById('net-status')?.textContent === 'STABLE'")
                page.locator('[data-action="openModal-reminders"]').click()
                page.locator('[data-action="addQuickReminder-Tea-Coffee-Break-5"]').click()
                assert page.locator("#reminders-list-box").get_by_text("Tea / Coffee Break").is_visible()
                page.reload()
                page.wait_for_function("document.getElementById('net-status')?.textContent === 'STABLE'")
                assert not errors,errors
                browser.close()
                print("Browser pairing, authenticated WebSocket, reminder and reconnect passed.")
        finally:
            server.should_exit = True
            worker.join(5)


if __name__ == "__main__":
    main()
