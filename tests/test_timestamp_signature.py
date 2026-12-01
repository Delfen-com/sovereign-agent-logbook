"""timestamp-verify checks the service's signature with OpenSSL.

A local certificate authority and time stamp service, made with the openssl
command, sign real tokens, so no network is needed.
"""

import shutil
import subprocess

import pytest

from sovereign_agent_logbook import Event, Logbook
from sovereign_agent_logbook import timestamp as T
from sovereign_agent_logbook.cli import main

needs_openssl = pytest.mark.skipif(not shutil.which("openssl"), reason="openssl not installed")

TS_CONF = """
[ tsa ]
default_tsa = tsa_config
[ tsa_config ]
serial = {serial}
signer_digest = sha256
default_policy = 1.2.3.4.1
digests = sha256
accuracy = secs:1
ess_cert_id_alg = sha256
"""


def _run(*args, cwd):
    subprocess.run(["openssl", *args], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def local_tsa(tmp_path_factory):
    """A CA certificate and a time stamping certificate signed by it."""
    d = tmp_path_factory.mktemp("tsa")
    (d / "ext.cnf").write_text(
        "[ext]\nbasicConstraints=CA:FALSE\nextendedKeyUsage=critical,timeStamping\n"
        "keyUsage=critical,digitalSignature\n"
    )
    _run("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "ca.key", "-out", "ca.crt",
         "-days", "2", "-subj", "/CN=Test CA", cwd=d)
    _run("req", "-newkey", "rsa:2048", "-nodes", "-keyout", "tsa.key", "-out", "tsa.csr",
         "-subj", "/CN=Test TSA", cwd=d)
    _run("x509", "-req", "-in", "tsa.csr", "-CA", "ca.crt", "-CAkey", "ca.key",
         "-CAcreateserial", "-out", "tsa.crt", "-days", "2", "-extfile", "ext.cnf",
         "-extensions", "ext", cwd=d)
    (d / "ts.cnf").write_text(TS_CONF.format(serial=d / "serial"))
    (d / "serial").write_text("01\n")
    return d


def _stamped_anchor(tmp_path, tsa_dir):
    """An anchor file whose last line carries a token signed by the local TSA."""
    lb = Logbook(tmp_path / "log.jsonl")
    lb.append(Event(agent_id="a", model="m", action="x"))
    anchors = tmp_path / "anchors.jsonl"
    main(["--path", str(lb.path), "anchor", "--to", str(anchors)])
    lineno, line = T.last_anchor_line(anchors)
    req = tmp_path / "req.tsq"
    req.write_bytes(T.build_request(T.digest_of_line(line), 42))
    _run("ts", "-reply", "-config", str(tsa_dir / "ts.cnf"), "-queryfile", str(req),
         "-signer", str(tsa_dir / "tsa.crt"), "-inkey", str(tsa_dir / "tsa.key"),
         "-out", str(T.token_path(anchors, lineno)), cwd=tmp_path)
    return anchors, T.token_path(anchors, lineno)


@needs_openssl
def test_good_signature_passes(tmp_path, local_tsa, capsys):
    anchors, _ = _stamped_anchor(tmp_path, local_tsa)
    assert main(["timestamp-verify", "--anchor", str(anchors),
                 "--ca-file", str(local_tsa / "ca.crt")]) == 0
    assert "signature checked by OpenSSL" in capsys.readouterr().out


@needs_openssl
def test_unknown_signer_fails_with_a_hint(tmp_path, local_tsa, capsys):
    anchors, _ = _stamped_anchor(tmp_path, local_tsa)
    # the default trust store does not know the test CA
    assert main(["timestamp-verify", "--anchor", str(anchors)]) == 1
    out = capsys.readouterr().out
    assert "signature does not check out" in out
    assert "--ca-file" in out


@needs_openssl
def test_damaged_token_fails(tmp_path, local_tsa, capsys):
    """Damage outside the fields the logbook reads: only the signature check sees it."""
    anchors, tok = _stamped_anchor(tmp_path, local_tsa)
    data = bytearray(tok.read_bytes())
    info = T.parse_response(bytes(data))
    # flip one byte in the signature value at the end of the file
    data[-10] ^= 0xFF
    tok.write_bytes(bytes(data))
    assert T.parse_response(bytes(data))["digest"] == info["digest"]  # still reads fine
    assert main(["timestamp-verify", "--anchor", str(anchors), "--no-signature"]) == 0
    capsys.readouterr()
    assert main(["timestamp-verify", "--anchor", str(anchors),
                 "--ca-file", str(local_tsa / "ca.crt")]) == 1
    assert "signature does not check out" in capsys.readouterr().out


@needs_openssl
def test_changed_line_still_fails_before_the_signature(tmp_path, local_tsa, capsys):
    anchors, _ = _stamped_anchor(tmp_path, local_tsa)
    anchors.write_text(anchors.read_text().replace('"seq":1', '"seq":7'))
    assert main(["timestamp-verify", "--anchor", str(anchors),
                 "--ca-file", str(local_tsa / "ca.crt")]) == 1
    assert "changed after it was stamped" in capsys.readouterr().out


@needs_openssl
def test_without_openssl_it_says_so(tmp_path, local_tsa, capsys, monkeypatch):
    anchors, _ = _stamped_anchor(tmp_path, local_tsa)
    monkeypatch.setattr(T.shutil, "which", lambda name: None)
    assert main(["timestamp-verify", "--anchor", str(anchors)]) == 0
    assert "signature NOT checked: openssl not found" in capsys.readouterr().out
