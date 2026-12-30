# Unless explicitly stated otherwise all files in this repository are licensed under the BSD-3-Clause License.
# This product includes software developed at Datadog (https://www.datadoghq.com/).
# Copyright 2015-Present Datadog, Inc
import mock
import pytest

from datadog.api.http_client import Urllib3Client

urllib3 = pytest.importorskip("urllib3")


@pytest.fixture
def tls_options():
    """
    Return a function that sends a request with the given `verify` value, and returns the TLS options of the pool used.
    """
    pools = []

    def fake_request(self, *args, **kwargs):
        pools.append(self)
        return mock.Mock(status=200)

    def request(verify):
        Urllib3Client.request("GET", "https://example.com", {}, {}, None, 1, None, verify, 1)
        return {
            key: value
            for key, value in pools[-1].connection_pool_kw.items()
            if key in ("cert_reqs", "ca_certs", "ca_cert_dir")
        }

    request.pools = pools
    with mock.patch.object(Urllib3Client, "_pools", {}), mock.patch.object(
        urllib3.PoolManager, "request", fake_request
    ):
        yield request


class TestUrllib3Client(object):
    def test_verify_applies_to_each_request(self, tls_options):
        assert tls_options(False) == {"cert_reqs": "CERT_NONE"}
        assert tls_options(True) == {"cert_reqs": "CERT_REQUIRED"}
        assert tls_options(False) == {"cert_reqs": "CERT_NONE"}

    def test_verify_with_ca_bundle(self, tls_options, tmpdir):
        ca_file = tmpdir.join("ca.pem")
        ca_file.write("")

        assert tls_options(True) == {"cert_reqs": "CERT_REQUIRED"}
        assert tls_options(str(ca_file)) == {"cert_reqs": "CERT_REQUIRED", "ca_certs": str(ca_file)}
        assert tls_options(str(tmpdir)) == {"cert_reqs": "CERT_REQUIRED", "ca_cert_dir": str(tmpdir)}

    def test_pool_is_reused(self, tls_options):
        for verify in (True, False, True, False):
            tls_options(verify)

        assert tls_options.pools[0] is tls_options.pools[2]
        assert tls_options.pools[1] is tls_options.pools[3]
