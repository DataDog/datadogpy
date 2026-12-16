import os
import itertools
import shutil
import socket
import tempfile
import threading
import time

import mock
import pytest

from datadog.dogstatsd.base import DogStatsd, SUPPORTS_FORKING


@pytest.mark.parametrize(
    "disable_background_sender, disable_buffering",
    list(itertools.product([True, False], [True, False])),
)
def test_register_at_fork(disable_background_sender, disable_buffering):
    if not SUPPORTS_FORKING:
        pytest.skip("os.register_at_fork is required for this test")

    statsd = DogStatsd(
        telemetry_min_flush_interval=0,
        disable_background_sender=disable_background_sender,
        disable_buffering=disable_buffering,
    )

    tracker = {}

    def track(method):
        def inner(*args, **kwargs):
            method(*args, **kwargs)
            tracker[method] = True

        return inner

    statsd.pre_fork = track(statsd.pre_fork)
    statsd.post_fork_parent = track(statsd.post_fork_parent)

    pid = os.fork()
    if pid == 0:
        os._exit(0)

    assert pid > 0
    os.waitpid(pid, 0)

    assert len(tracker) == 2


@pytest.mark.parametrize(
    "disable_background_sender, disable_buffering",
    list(itertools.product([True, False], [True, False])),
)
def test_post_fork_does_not_log(disable_background_sender, disable_buffering):
    """
    post_fork_child/post_fork_parent run from an os.register_at_fork(after_in_child=...)
    callback, where logging.Logger.debug() is not safe: it can block acquiring a
    StreamHandler's own lock, left permanently locked in the child if some other thread
    held it at the instant of fork (no thread survives fork to release it there). Neither
    should log anything, regardless of config, so there's nothing here for that lock to
    block on.
    """
    if not SUPPORTS_FORKING:
        pytest.skip("os.register_at_fork is required for this test")

    statsd = DogStatsd(
        telemetry_min_flush_interval=0,
        disable_background_sender=disable_background_sender,
        disable_buffering=disable_buffering,
    )
    try:
        with mock.patch("datadog.dogstatsd.base.log") as log:
            statsd.pre_fork()
            statsd.post_fork_parent()
            log.debug.assert_not_called()

            statsd.pre_fork()
            statsd.post_fork_child()
            log.debug.assert_not_called()
    finally:
        statsd.stop()


def test_post_fork_child_does_not_log_on_socket_close_error():
    """
    close_socket() (called from post_fork_child(), see test_post_fork_does_not_log's
    docstring for why logging there is unsafe) logs at error level if the socket's own
    close() raises OSError. That has to be suppressed too, not just the debug calls in
    _start_flush_thread/_start_sender_thread.
    """
    if not SUPPORTS_FORKING:
        pytest.skip("os.register_at_fork is required for this test")

    statsd = DogStatsd(telemetry_min_flush_interval=0)
    try:
        broken_socket = mock.Mock()
        broken_socket.close.side_effect = OSError("boom")
        statsd._socket = broken_socket
        statsd._telemetry_socket = broken_socket

        with mock.patch("datadog.dogstatsd.base.log") as log:
            statsd.pre_fork()
            statsd.post_fork_child()
            log.error.assert_not_called()
            log.debug.assert_not_called()
    finally:
        statsd.stop()


def sender_a(statsd, running):
    while running[0]:
        statsd.gauge("spam", 1)


def sender_b(statsd, signal):
    while running[0]:
        with statsd:
            statsd.gauge("spam", 1)

@pytest.mark.parametrize(
    "disable_background_sender, disable_buffering, sender",
    list(itertools.product([True, False], [True, False], [sender_a, sender_b])),
)
def test_fork_with_thread(disable_background_sender, disable_buffering, sender):
    if not SUPPORTS_FORKING:
        pytest.skip("os.register_at_fork is required for this test")

    statsd = DogStatsd(
        telemetry_min_flush_interval=0,
        disable_background_sender=disable_background_sender,
        disable_buffering=disable_buffering,
    )

    sender = None
    try:
        sender_running = [True]
        sender = threading.Thread(target=sender, args=(statsd, sender_running))
        sender.daemon = True
        sender.start()

        pid = os.fork()
        if pid == 0:
            os._exit(42)

        assert pid > 0
        (_, status) = os.waitpid(pid, 0)

        assert os.WEXITSTATUS(status) == 42
    finally:
        statsd.stop()
        if sender:
            sender_running[0] = False
            sender.join()


def test_fork_does_not_stall_or_drop_while_agent_is_unreachable():
    """Regression for the fork-stall incident.

    With socket_connect_retry=True and the Agent unreachable, pre_fork()
    (run here only via the automatic os.register_at_fork hook, exactly as
    in production -- no manual pre_fork()/post_fork_parent() calls) used to
    block any os.fork() in the process for up to a minute, then drop
    whatever was queued. It must now return almost immediately, and the
    parent must still deliver that payload once the Agent is reachable.
    """
    if not SUPPORTS_FORKING:
        pytest.skip("os.register_at_fork is required for this test")

    socket_dir = tempfile.mkdtemp()
    socket_path = os.path.join(socket_dir, "agent.sock")
    statsd = DogStatsd(
        socket_path="unixstream://" + socket_path,
        socket_connect_retry=True,
        disable_background_sender=False,
        sender_queue_expiry_seconds=300,
    )
    try:
        statsd.increment("fork.stall.regression")
        time.sleep(0.2)  # let the sender notice the connection failure and start retrying

        t0 = time.time()
        pid = os.fork()
        if pid == 0:
            os._exit(0)
        assert pid > 0
        os.waitpid(pid, 0)
        elapsed = time.time() - t0

        assert elapsed < 5.0, "os.fork() blocked for %.1fs waiting on the unreachable Agent" % elapsed
        assert statsd.packets_dropped_writer == 0

        # Bring the "Agent" up now and confirm the parent's resumed sender
        # actually delivers the payload that was queued before the fork,
        # instead of having dropped it or left it stuck.
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        listener.bind(socket_path)
        listener.listen(1)
        listener.settimeout(5)
        conn, _ = listener.accept()
        try:
            data = conn.recv(4096)
        finally:
            conn.close()
            listener.close()

        assert b"fork.stall.regression" in data
        assert statsd.packets_dropped_writer == 0
    finally:
        statsd.stop(2.0)
        shutil.rmtree(socket_dir, ignore_errors=True)


def test_fork_child_does_not_redeliver_the_parents_backlog():
    """The forked child must start with an empty sender queue.

    Whatever was still queued at fork time is the parent's to keep
    retrying/delivering (see test_fork_does_not_stall_or_drop_while_agent_is_unreachable);
    resuming the same backlog in the child too would deliver it twice.
    """
    if not SUPPORTS_FORKING:
        pytest.skip("os.register_at_fork is required for this test")

    socket_dir = tempfile.mkdtemp()
    socket_path = os.path.join(socket_dir, "agent.sock")
    statsd = DogStatsd(
        socket_path="unixstream://" + socket_path,
        socket_connect_retry=True,
        disable_background_sender=False,
        sender_queue_expiry_seconds=300,
    )
    try:
        statsd.increment("fork.child.regression")
        time.sleep(0.2)

        read_fd, write_fd = os.pipe()
        pid = os.fork()
        if pid == 0:
            # Child: report whether post_fork_child() left the queue empty,
            # then exit without otherwise touching the client.
            os.close(read_fd)
            queue = statsd._queue
            empty = queue is None or queue.empty()
            os.write(write_fd, b"1" if empty else b"0")
            os.close(write_fd)
            os._exit(0)

        os.close(write_fd)
        os.waitpid(pid, 0)
        result = os.read(read_fd, 1)
        os.close(read_fd)

        assert result == b"1", "the forked child must start with an empty queue, not the parent's backlog"
    finally:
        statsd.stop(2.0)
        shutil.rmtree(socket_dir, ignore_errors=True)
