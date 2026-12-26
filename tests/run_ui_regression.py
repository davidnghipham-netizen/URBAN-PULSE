"""Reproducible UI tests with isolated temporary cache and synthetic service fixture.

Usage: python tests/run_ui_regression.py [offline|standalone|http]
No external model fetch and no private legacy database access.
"""
from pathlib import Path
import os
import runpy
import socket
import sys
import tempfile
from threading import Thread
import time
from unittest.mock import patch
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from test_core import fake_payload, NOW

def main(mode):
    if mode not in ("offline","standalone","http"):
        raise ValueError("Expected offline, standalone or http")
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["URBAN_PULSE_LEGACY_DB"]=str(Path(tmp)/"absent.db")
        os.environ["URBAN_PULSE_CACHE_DB"]=str(Path(tmp)/"fixture.sqlite3")
        from backend.service import EnvironmentalService
        from backend.storage import Cache
        from backend import main as api_main
        service=EnvironmentalService(Cache(Path(tmp)/"fixture.sqlite3"),fake_payload)
        # Keep test model timestamps deterministic; mark this source as synthetic here,
        # never write these results into the reference or product evidence directory.
        actual_snapshot=service.snapshot
        def fixed_snapshot(*args, **kwargs):
            kwargs["now"]=NOW
            return actual_snapshot(**kwargs)
        service.snapshot=fixed_snapshot
        if mode=="offline":
            os.environ["URBAN_PULSE_API"]="http://127.0.0.1:1"
            runpy.run_path(str(ROOT/"ui_smoke.py"),run_name="__main__")
        elif mode=="standalone":
            os.environ.pop("URBAN_PULSE_API",None)
            with patch("backend.service.EnvironmentalService",return_value=service):
                runpy.run_path(str(ROOT/"ui_smoke.py"),run_name="__main__")
        else:
            import uvicorn
            # Bind a socket first to avoid conflicts before launching the HTTP fixture.
            with socket.socket() as sock:
                sock.bind(("127.0.0.1",0))
                sock.listen(16)
                port=sock.getsockname()[1]
                url=f"http://127.0.0.1:{port}"
                os.environ["URBAN_PULSE_API"]=url
                server=uvicorn.Server(uvicorn.Config(api_main.app,log_level="warning"))
                with patch.object(api_main,"service",return_value=service):
                    thread=Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
                    thread.start()
                    try:
                        for _ in range(100):
                            try:
                                with urlopen(url+"/health",timeout=.3) as response:
                                    if response.status==200: break
                            except OSError:
                                time.sleep(.1)
                        else:
                            raise RuntimeError("Fixture API did not start")
                        runpy.run_path(str(ROOT/"ui_smoke.py"),run_name="__main__")
                    finally:
                        server.should_exit=True
                        thread.join(timeout=5)
                        if thread.is_alive():
                            raise RuntimeError("Fixture API did not stop")

if __name__=="__main__":
    main(sys.argv[1] if len(sys.argv)>1 else "offline")
