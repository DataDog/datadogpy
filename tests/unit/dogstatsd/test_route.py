# Unless explicitly stated otherwise all files in this repository are licensed under the BSD-3-Clause License.
# This product includes software developed at Datadog (https://www.datadoghq.com/).
# Copyright 2015-Present Datadog, Inc
from mock import mock_open, patch
import pytest

from datadog.dogstatsd.route import UnresolvableDefaultRoute, get_default_route


def _mock_route_file(content):
    m = mock_open(read_data=content)
    m.return_value.readlines.return_value = content.split("\n")
    return patch("datadog.dogstatsd.route.open", m, create=True)


def test_default_route_skips_non_gateway_and_down_routes():
    # Interface-only default route (e.g. WireGuard/VPN with Flags=0001, Gateway=00000000)
    # and down gateway route (Flags=0002) appear before the active default gateway (Flags=0003).
    route_table = "\n".join([
        "Iface\tDestination\tGateway \tFlags\tRefCnt\tUse\tMetric\tMask\t\tMTU\tWindow\tIRTT",
        "wg0\t00000000\t00000000\t0001\t0\t0\t50\t00000000\t0\t0\t0",
        "eth1\t00000000\t020011AC\t0002\t0\t0\t100\t00000000\t0\t0\t0",
        "eth0\t00000000\t010011AC\t0003\t0\t0\t200\t00000000\t0\t0\t0",
        "",
    ])
    with _mock_route_file(route_table):
        assert get_default_route() == "172.17.0.1"


def test_default_route_handles_blank_lines_and_no_gateway():
    route_table = "\n".join([
        "Iface\tDestination\tGateway \tFlags\tRefCnt\tUse\tMetric\tMask\t\tMTU\tWindow\tIRTT",
        "",
        "wg0\t00000000\t00000000\t0001\t0\t0\t0\t00000000\t0\t0\t0",
        "eth0\t000011AC\t00000000\t0001\t0\t0\t0\t0000FFFF\t0\t0\t0",
        "",
    ])
    with _mock_route_file(route_table):
        with pytest.raises(UnresolvableDefaultRoute):
            get_default_route()
