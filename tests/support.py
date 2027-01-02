"""Disposable local installation. Never uses the operator database or credentials."""
from contextlib import contextmanager,redirect_stdout
from pathlib import Path
import io, tempfile, threading, secrets
from werkzeug.serving import make_server
from server import create_app
import logging

@contextmanager
def installation(engine=None,network=False):
    with tempfile.TemporaryDirectory() as folder:
        code=secrets.token_urlsafe()
        password=secrets.token_urlsafe()
        with redirect_stdout(io.StringIO()):
            app=create_app(Path(folder)/'testing.sqlite3',engine=engine,code=code)
        app.testing=True
        data=dict(username="Review Team",email="test@example.invalid",password=password,code=code)
        if not network:
            yield app,data
            return
        logging.getLogger('werkzeug').setLevel(logging.WARNING)
        http=make_server('127.0.0.1',0,app,threaded=True)
        thr=threading.Thread(target=http.serve_forever,daemon=True)
        thr.start()
        try:
            yield f'http://127.0.0.1:{http.server_port}',data
        finally:
            http.shutdown()
            http.server_close()
            thr.join()
