"""HTTPS for the few read-only requests AjoloMonitor makes (DeepSeek, Google Calendar).

The packaged executable carries its own OpenSSL, which looks for certificates where the machine
that built it keeps them. Point it at this system's own list; Windows uses its certificate store.
(AJOLOCODE fork: this used to live in update.py, removed with the updater.)
"""

from __future__ import annotations

import os
import ssl
import sys

# Where each system keeps its trusted certificates.
CA_BUNDLES = ("/etc/ssl/certs/ca-certificates.crt",  # Debian, Ubuntu, Arch, Alpine
              "/etc/pki/tls/certs/ca-bundle.crt",    # Fedora, RHEL
              "/etc/ssl/ca-bundle.pem",              # openSUSE
              "/etc/ssl/cert.pem")                   # macOS and others


def ssl_context() -> ssl.SSLContext:
    if sys.platform != "win32" and not os.environ.get("SSL_CERT_FILE"):
        for bundle in CA_BUNDLES:
            if os.path.isfile(bundle):
                return ssl.create_default_context(cafile=bundle)
    return ssl.create_default_context()
