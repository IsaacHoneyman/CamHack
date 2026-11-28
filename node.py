from __future__ import annotations

from collections import deque
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from edge import Edge
    from packet import Packet


class Node:
    """A person in the network.

    Packets arrive in the inbox. When the person is free they take the whole
    inbox as one batch and work through it at `process_rate` packets per tick
    (can be fractional, e.g. 0.5 = one packet every two ticks). Nothing is
    passed on until the entire batch is done; then the batch moves to the
    outbox to be sent along edges. Packets that arrive mid-batch wait for the
    next batch.

    A crashed person stays down until the player reboots them. What they held
    is kept and resumes after the reboot; anything arriving while they're down
    is lost. A reboot is attempted on the
    next tick and only sometimes works (see Simulation.reboot_chances).
    """

    def __init__(self, name: str, process_rate: float = 1.0, x: float = 0.0, y: float = 0.0):
        if process_rate <= 0:
            raise ValueError("process_rate must be positive")
        self.name = name
        self.process_rate = process_rate
        self.x = x
        self.y = y
        self.edges: list[Edge] = []  # adjacency list

        self.is_down = False         # crashed; hidden from the player
        self.reboot_pending = False  # a reboot will be attempted next tick
        self.reboot_attempts = 0     # attempts made during the current outage
        # What a crashed person still *appears* to be working on, so the UI can show
        # them "buffering" exactly like a busy person (the player can't tell which).
        self.stuck_count = 0         # packets they held at the crash + ones that arrived since
        self.stuck_frac = 0.0        # batch progress frozen at the moment of the crash

        self.inbox: deque[Packet] = deque()
        self.processing: list[Packet] = []
        self.progress = 0.0          # packets' worth of work done on current batch
        self.outbox: deque[Packet] = deque()

    @property
    def pos(self) -> tuple[float, float]:
        return (self.x, self.y)

    @property
    def current_packets(self) -> list[Packet]:
        return [*self.inbox, *self.processing, *self.outbox]

    def add_edge(self, edge: Edge) -> None:
        if edge not in self.edges:
            self.edges.append(edge)

    def neighbours(self) -> list[Node]:
        return [edge.other(self) for edge in self.edges]

    def edge_to(self, other: Node) -> Edge | None:
        for edge in self.edges:
            if edge.other(self) is other:
                return edge
        return None

    def receive(self, packet: Packet) -> None:
        self.inbox.append(packet)

    def process(self) -> list[Packet]:
        """Do one tick of work. Returns the batch if it finished this tick."""
        if not self.processing:
            if not self.inbox:
                return []
            self.processing = list(self.inbox)
            self.inbox.clear()
            self.progress = 0.0

        self.progress += self.process_rate
        if self.progress + 1e-9 >= len(self.processing):
            done, self.processing = self.processing, []
            self.progress = 0.0
            return done
        return []

    def crash(self) -> list[Packet]:
        """Go down. Pigeons already held stay put (frozen, batch progress kept)
        and carry on once the person is back up; only pigeons that *arrive*
        while they're down are lost. Returns the packets lost by crashing:
        none, but callers still treat the result as losses."""
        self.is_down = True
        self.stuck_frac = self.progress / len(self.processing) if self.processing else 0.0
        self.stuck_count = len(self.current_packets)
        return []

    def request_reboot(self) -> list[Packet]:
        """Queue a reboot for next tick. Rebooting a healthy person restarts
        them too (they go down now): they keep what they hold, but anything
        arriving before they're back up is lost. Returns the packets lost (none)."""
        dropped = [] if self.is_down else self.crash()
        self.reboot_pending = True
        return dropped

    def recover(self) -> None:
        self.is_down = False
        self.reboot_attempts = 0
        self.stuck_count = 0
        self.stuck_frac = 0.0

    def __repr__(self) -> str:
        return f"Node({self.name})"
