"""Live delivery over WebSocket (RT-1 to RT-7, WS-1 to WS-9; ADR 0020 M1a, M2a to M2h, M5a to M5d, A23a; `04`
stages 3, 4, 7; `05` P22 to P30; `02` stage 6)."""


def wake(state) -> None:  # noqa: ANN001
    """After a commit that emitted an event or ended a session: wake this process's dispatcher now (P7, WS-8).
    Without it the change still reaches open sockets at the next safety-net tick (M2h)."""
    hub = getattr(state, "hub", None)
    if hub is not None:
        hub.notify()
