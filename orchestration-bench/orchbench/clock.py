"""A clock that jumps instead of waiting, so simulated runs have wall-clock times but take none."""
import asyncio
import selectors


class _Jump(selectors.SelectSelector):
    now = 0.0

    def select(self, timeout=None):
        if timeout is None:
            raise RuntimeError("deadlock: every task is waiting and nothing is scheduled")
        self.now += max(timeout, 0)
        return []


class VirtualLoop(asyncio.SelectorEventLoop):
    def __init__(self):
        self._jump = _Jump()
        super().__init__(self._jump)

    def time(self):
        return self._jump.now

    def _make_self_pipe(self):          # no signals or threads in virtual time
        pass

    def _close_self_pipe(self):
        pass


def run_virtual(coro):
    loop = VirtualLoop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def run_real(coro):
    return asyncio.run(coro)
