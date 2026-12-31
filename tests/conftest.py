import os
import socket
import subprocess
import time
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]


class Server:
    def __init__(self, db):
        self.db = db
        self.process = None
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"

    def start(self):
        environment = os.environ.copy()
        environment.update(COMMERCE_DB_URL=f"sqlite:///{self.db}", COMMERCE_SEED_COUNT="40", PYTHONUNBUFFERED="1")
        self.log = open(self.db.parent / "server.log", "ab")
        self.process = subprocess.Popen([os.environ["PYTHON"], "-m", "uvicorn", "main:app", "--app-dir", str(ROOT / "environment/app"), "--host", "127.0.0.1", "--port", str(self.port)], cwd=ROOT, env=environment, stdout=self.log, stderr=subprocess.STDOUT)
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise RuntimeError(f"Server exited with {self.process.returncode}; see {self.db.parent / 'server.log'}")
            try:
                if httpx.get(self.url + "/health", timeout=0.3).status_code == 200:
                    return
            except httpx.HTTPError:
                time.sleep(0.05)
        raise RuntimeError("Server did not become healthy")

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
        if hasattr(self, "log"):
            self.log.close()

    def restart(self):
        self.stop()
        self.start()


@pytest.fixture()
def db(tmp_path):
    return tmp_path / "commerce.db"


@pytest.fixture()
def server(db):
    instance = Server(db)
    instance.start()
    yield instance
    instance.stop()


@pytest.fixture()
def client(server):
    with httpx.Client(base_url=server.url, timeout=30) as instance:
        yield instance


@pytest.fixture()
def restart(server):
    return server.restart
