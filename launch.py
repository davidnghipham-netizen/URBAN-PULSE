"""Launch both local services, with optional alternate ports."""
import argparse
from subprocess import Popen
from urllib.request import urlopen
from pathlib import Path
import os
import socket
import sys
import time
import webbrowser

ROOT = Path(__file__).resolve().parent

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

def port(value):
    parsed=int(value)
    if not 1<=parsed<=65535:
        raise argparse.ArgumentTypeError("Port must be in 1..65535")
    return parsed

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-port",type=port,default=8010)
    parser.add_argument("--ui-port",type=port,default=8510)
    parser.add_argument("--no-browser",action="store_true")
    args=parser.parse_args()
    if args.api_port==args.ui_port:
        parser.error("API and dashboard ports must be different")
    conflicts=[p for p in (args.api_port,args.ui_port) if not port_free(p)]
    if conflicts:
        sys.exit(f"Port(s) {', '.join(map(str,conflicts))} already in use. Close the earlier Urban Pulse launcher, or run start.bat --api-port 8011 --ui-port 8511.")
    api=f"http://127.0.0.1:{args.api_port}"
    ui=f"http://127.0.0.1:{args.ui_port}"
    processes=[]
    try:
        backend=Popen([sys.executable,"-m","uvicorn","backend.main:app","--host","127.0.0.1","--port",str(args.api_port)],cwd=ROOT)
        processes.append(backend)
        ready(api+"/health",backend)
        env=dict(os.environ,URBAN_PULSE_API=api)
        dashboard=Popen([sys.executable,"-m","streamlit","run","dashboard/app.py","--server.address=127.0.0.1",f"--server.port={args.ui_port}","--server.headless=true"],cwd=ROOT,env=env)
        processes.append(dashboard)
        ready(ui+"/_stcore/health",dashboard)
        print(f"Urban Pulse is ready: {ui}\nPress Ctrl+C to stop both services.",flush=True)
        if not args.no_browser:
            webbrowser.open(ui)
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

if __name__=="__main__":
    try:
        main()
    except RuntimeError as exc:
        print(exc,file=sys.stderr)
        sys.exit(1)
