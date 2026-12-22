"""One-command local launcher with child-process lifecycle management."""
from subprocess import Popen
from urllib.request import urlopen
from pathlib import Path
import os
import socket
import sys
import time
import webbrowser

ROOT = Path(__file__).resolve().parent
API_PORT, UI_PORT = 8010, 8510
API = f"http://127.0.0.1:{API_PORT}"
UI = f"http://localhost:{UI_PORT}"


def port_free(port):
    with socket.socket() as sock:
        return sock.connect_ex(("127.0.0.1", port)) != 0


def ready(url, proc, seconds=45):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        if proc.poll() is not None:
            raise RuntimeError(f"Process exited with code {proc.returncode}")
        try:
            with urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return
        except OSError:
            time.sleep(0.3)
    raise RuntimeError(f"Timed out starting {url}")


def main():
    if not all(port_free(p) for p in (API_PORT, UI_PORT)):
        sys.exit("Port 8010 or 8510 is already in use. Close the earlier Urban Pulse v3 window and retry.")
    processes = []
    try:
        backend = Popen([sys.executable,"-m","uvicorn","backend.main:app","--host","127.0.0.1","--port",str(API_PORT)],cwd=ROOT)
        processes.append(backend)
        ready(API+"/health",backend)
        env = dict(os.environ,URBAN_PULSE_API=API)
        dashboard = Popen([sys.executable,"-m","streamlit","run","dashboard/app.py","--server.address=127.0.0.1",f"--server.port={UI_PORT}","--server.headless=true"],cwd=ROOT,env=env)
        processes.append(dashboard)
        ready(UI+"/_stcore/health",dashboard)
        print(f"Urban Pulse is ready: {UI}\nPress Ctrl+C to stop both services.",flush=True)
        webbrowser.open(UI)
        while all(p.poll() is None for p in processes):
            time.sleep(0.5)
        raise RuntimeError("One Urban Pulse service stopped unexpectedly.")
    except KeyboardInterrupt:
        print("\nStopping Urban Pulse.")
    finally:
        for p in reversed(processes):
            if p.poll() is None:
                p.terminate()
        for p in reversed(processes):
            try:
                p.wait(timeout=5)
            except Exception:
                p.kill()
                p.wait()


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as exc:
        print(exc,file=sys.stderr)
        sys.exit(1)
