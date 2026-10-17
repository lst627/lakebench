"""Best-effort SIGTERM finalization, not proof of safe state restoration."""
from contextlib import contextmanager
import signal


class TerminationRequested(KeyboardInterrupt):
    pass


def check_termination(state):
    if state['signal'] is not None and not state['cleanup']:
        raise TerminationRequested()


@contextmanager
def termination_guard():
    state = {'signal':None, 'cleanup':False, 'input_wait':False}
    previous = signal.getsignal(signal.SIGTERM)

    def request_termination(number, frame):
        if state['signal'] is not None:
            return
        state['signal'] = signal.Signals(number).name
        if state['input_wait'] and not state['cleanup']:
            raise TerminationRequested()

    signal.signal(signal.SIGTERM, request_termination)
    try:
        yield state
    finally:
        signal.signal(signal.SIGTERM, previous)
