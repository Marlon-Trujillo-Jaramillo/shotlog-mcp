import os
import tempfile

# server.py builds a Store at import time; keep it out of the real home folder.
os.environ.setdefault("SHOTLOG_DIR", tempfile.mkdtemp(prefix="shotlog-test-"))
