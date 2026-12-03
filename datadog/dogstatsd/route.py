# Unless explicitly stated otherwise all files in this repository are licensed under the BSD-3-Clause License.
# This product includes software developed at Datadog (https://www.datadoghq.com/).
# Copyright 2015-Present Datadog, Inc
"""
Helper(s), resolve the system's default interface.
"""
# stdlib
import socket
import struct


# Linux route flags from <linux/route.h>
_RTF_UP = 0x1
_RTF_GATEWAY = 0x2
_RTF_DEFAULT_GATEWAY = _RTF_UP | _RTF_GATEWAY


class UnresolvableDefaultRoute(Exception):
    """
    Unable to resolve system's default route.
    """


def get_default_route():
    # type: () -> str
    """
    Return the system default interface using the proc filesystem.

    Returns:
        string: default route

    Raises:
        `NotImplementedError`: No proc filesystem is found (non-Linux systems)
        `UnresolvableDefaultRoute`: No default route found
    """
    try:
        with open("/proc/net/route") as f:
            for line in f.readlines():
                fields = line.strip().split()
                if len(fields) < 4 or fields[1] != "00000000":
                    continue
                try:
                    flags = int(fields[3], 16)
                    gateway = int(fields[2], 16)
                except ValueError:
                    continue
                if flags & _RTF_DEFAULT_GATEWAY == _RTF_DEFAULT_GATEWAY:
                    return socket.inet_ntoa(struct.pack("<L", gateway))
    except IOError:
        raise NotImplementedError(
            u"Unable to open `/proc/net/route`. `use_default_route` option is available on Linux only."
        )

    raise UnresolvableDefaultRoute(u"Unable to resolve the system default's route.")
