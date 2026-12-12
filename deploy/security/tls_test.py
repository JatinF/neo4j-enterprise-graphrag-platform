"""Run Neo4j with Bolt TLS required and check what clients can and cannot do.

Starts its own container with a throwaway certificate authority. Needs docker and openssl.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

from neo4j import GraphDatabase

sys.path.insert(0, str(Path(__file__).parents[1] / "resilience"))
from report import Report, wait_for  # noqa: E402

PASSWORD = "ci-password"
ENV = {
    "NEO4J_AUTH": f"neo4j/{PASSWORD}", "NEO4J_ACCEPT_LICENSE_AGREEMENT": "eval", "NEO4J_PLUGINS": '["apoc"]',
    "NEO4J_server_bolt_tls__level": "REQUIRED", "NEO4J_dbms_ssl_policy_bolt_enabled": "true",
    "NEO4J_dbms_ssl_policy_bolt_base__directory": "/ssl", "NEO4J_dbms_ssl_policy_bolt_private__key": "private.key",
    "NEO4J_dbms_ssl_policy_bolt_public__certificate": "public.crt",
    "NEO4J_dbms_ssl_policy_bolt_client__auth": "NONE",
}


def openssl(*args: str, cwd: Path) -> None:
    subprocess.run(["openssl", *args], cwd=cwd, check=True, capture_output=True)


def make_ca(d: Path, name: str) -> None:
    openssl("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", f"/CN={name}",
            "-keyout", f"{name}.key", "-out", f"{name}.crt", cwd=d)


def attempt(uri: str, ca: Path | None) -> tuple[bool, str]:
    """Connect using ca as the only extra trust anchor (None: the system store alone)."""
    if ca:
        os.environ["SSL_CERT_FILE"] = str(ca)
    else:
        os.environ.pop("SSL_CERT_FILE", None)
    d = GraphDatabase.driver(uri, auth=("neo4j", PASSWORD), connection_timeout=10)
    try:
        d.verify_connectivity()
        return True, "connected"
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"[:120].replace("\n", " ").replace("|", "/")
    finally:
        d.close()


def main() -> int:
    rep = Report("tls", "TLS-encrypted Neo4j connections",
                 "Neo4j 5 Enterprise container with server.bolt.tls_level=REQUIRED and a certificate for "
                 "'localhost' signed by a throwaway CA. Covers Bolt only, not HTTPS or cluster traffic.")
    d = Path(tempfile.mkdtemp())
    ssl = d / "ssl"
    ssl.mkdir()
    try:
        make_ca(d, "ca")
        make_ca(d, "other-ca")
        openssl("req", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=localhost", "-keyout", "ssl/private.key",
                "-out", "server.csr", cwd=d)
        (d / "san.cnf").write_text("subjectAltName=DNS:localhost\nextendedKeyUsage=serverAuth\n")
        openssl("x509", "-req", "-in", "server.csr", "-CA", "ca.crt", "-CAkey", "ca.key", "-CAcreateserial",
                "-days", "2", "-extfile", "san.cnf", "-out", "ssl/public.crt", cwd=d)
        for p in (d, ssl, *ssl.iterdir()):
            p.chmod(0o755 if p.is_dir() else 0o644)  # the container user must read the throwaway key
        env = [x for k, v in ENV.items() for x in ("-e", f"{k}={v}")]
        subprocess.run(["docker", "run", "-d", "--name", "neo4j-tls", "-p", "7687:7687", "-v", f"{ssl}:/ssl",
                        *env, "neo4j:5-enterprise"], check=True)
        ca = d / "ca.crt"
        wait_for(lambda: attempt("neo4j+s://localhost:7687", ca)[0], 240, what="Neo4j over TLS")

        for name, uri, trust, expect in (
            ("verified TLS with the issuing CA", "neo4j+s://localhost:7687", ca, True),
            ("plaintext connection refused", "neo4j://localhost:7687", ca, False),
            ("untrusted certificate refused", "neo4j+s://localhost:7687", None, False),
            ("certificate from another CA refused", "neo4j+s://localhost:7687", d / "other-ca.crt", False),
            ("host name not in the certificate refused", "bolt+s://127.0.0.1:7687", ca, False),
        ):
            ok, detail = attempt(uri, trust)
            rep.check(name, ok == expect, detail)

        p = subprocess.run(["openssl", "s_client", "-connect", "localhost:7687", "-CAfile", str(ca), "-brief"],
                           input="", capture_output=True, text=True, timeout=30)
        lines = [x for x in (p.stdout + p.stderr).splitlines() if x.startswith(("Protocol", "Ciphersuite"))]
        rep.check("negotiated TLS 1.2 or later", any("TLSv1.2" in x or "TLSv1.3" in x for x in lines),
                  "; ".join(lines))

        r = subprocess.run(
            [sys.executable, "deploy/auradb/connection-validation.py", "--out", "results/security-enterprise/tls",
             "--seed-scale", "0.1"],
            env={**os.environ, "SSL_CERT_FILE": str(ca), "NEO4J_URI": "neo4j+s://localhost:7687",
                 "NEO4J_PASSWORD": PASSWORD, "NEO4J_EDITION": "enterprise"}, capture_output=True, text=True)
        print(r.stdout, r.stderr)
        rep.check("migrations, ingestion and retrieval over TLS", r.returncode == 0,
                  "deployment validation script, see the tls report")
    except Exception as e:
        rep.check("test run completed", False, f"{type(e).__name__}: {e}"[:300])
    finally:
        rep.write("results/security-enterprise")
        subprocess.run(["docker", "rm", "-f", "neo4j-tls"], capture_output=True)
    return 0 if rep.passed else 1


if __name__ == "__main__":
    sys.exit(main())
