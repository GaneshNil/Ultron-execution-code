"""The native management boundary owns dashboard service and device changes."""
import asyncio
from hashlib import sha256

from core.policy import Denied, audit


class DesktopServices:
    def __init__(self, policy, workspace, *, review, conversation, authority):
        self.policy = policy
        self.workspace = workspace
        self.review = review
        self.conversation = conversation
        self.authority = authority
        self.dashboard = None
        self.task = None
        self._lock = asyncio.Lock()

    async def broadcast(self, event):
        if self.dashboard:
            await self.dashboard.broadcast(event)

    async def close(self):
        async with self._lock:
            dashboard, task = self.dashboard, self.task
            self.dashboard, self.task = None, None
            if task:
                await self._retire(dashboard, task)

    @staticmethod
    async def _retire(dashboard, task):
        try:
            if dashboard.server:
                dashboard.server.should_exit = True
            async with asyncio.timeout(3):
                await dashboard.revoke()
                await asyncio.shield(asyncio.gather(task, return_exceptions=True))
        except TimeoutError:
            audit("timeout", "desktop", "dashboard_stop", 0)
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    async def switch(self, *args, **kwargs):
        async with self._lock:
            return await self._switch(*args, **kwargs)

    async def _switch(self, host="127.0.0.1", peer=None, *, authority=None):
        if host != "127.0.0.1":
            self.policy.require_hud(authority)
        from dashboard.server import DashboardServer
        if self.policy.stopped.is_set():
            raise Denied()
        new = DashboardServer(self.workspace, stopped=self.policy.stopped.is_set,
                review=self.review, conversation=self.conversation, issuer=self.authority, host=host, peer=peer)
        old, previous = self.dashboard, self.task
        if previous and not previous.done() and old.host == host:
            if old.peer != new.peer:
                await old.revoke()
                old.peer = new.peer
            return old.origin + "\n" + old.trust
        candidate = asyncio.create_task(new.serve())
        try:
            async with asyncio.timeout(5):
                while not (new.server and new.server.started):
                    if candidate.done():
                        candidate.result()
                        raise RuntimeError("Dashboard stopped.")
                    await asyncio.sleep(.02)
        except BaseException:
            candidate.cancel()
            await asyncio.gather(candidate, return_exceptions=True)
            raise
        self.dashboard, self.task = new, candidate
        if previous:
            await self._retire(old, previous)
        audit("listening", "hud", "lan" if new.lan else "loopback", 2)
        return new.origin + "\n" + new.trust

    async def manage(self, action, *args, authority=None):
        self.policy.require_hud(authority)
        if self.policy.stopped.is_set():
            raise Denied()
        if action == "rotate":
            from dashboard.transport import private_ipv4, tls_files
            host = private_ipv4(args[0])
            async with self._lock:
                if self.dashboard and self.dashboard.host == host:
                    await self._switch(authority=authority)
                with tls_files(host, rotate=True) as (_, trust):
                    return trust
        if action == "network":
            return await self.switch(*args, authority=authority)
        d = self.dashboard
        if action == "workspace":
            return self.workspace.list() if self.workspace else []
        if action == "promote":
            owner, name, digest = args
            if self.workspace is None:
                raise Denied("Workspace unavailable.")
            data = self.workspace.read(owner, name)
            if sha256(data).hexdigest() != digest:
                raise Denied("File changed.")
            self.workspace.add("desktop", name, data)
            audit("promoted", "hud", "workspace", 2)
            return "Copied to desktop workspace for reviewed analysis."
        if action == "trash":
            if self.workspace is None:
                raise Denied("Workspace unavailable.")
            self.workspace.change_trash(*args)
            audit("completed", "hud", "workspace_trash", 2)
            return "Workspace updated."
        if not d or not d.server or not d.server.started or self.task.done():
            raise Denied("Dashboard unavailable.")
        if action == "pair":
            caps, = args
            pin = d.new_key(caps, authority=authority)
            return (d.origin, pin)
        if action == "devices":
            return d.active_devices()
        if action == "revoke":
            await d.revoke(*args)
            return "Device access revoked."
        if action == "share":
            owner, name, digest, device = args
            if not any(dev.id == device and d._valid(tok, "files") for tok, dev in d.devices.items()):
                raise Denied("Device unavailable.")
            if self.workspace is None:
                raise Denied("Workspace unavailable.")
            data = self.workspace.read(owner, name)
            if sha256(data).hexdigest() != digest:
                raise Denied("File changed after review.")
            self.workspace.add(device, name, data)
            audit("shared", "hud", "file", 3, device)
            return "File available to the selected device."
        raise Denied()
