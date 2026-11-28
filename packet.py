class Packet:
    """A single packet. All it knows is its own number."""

    def __init__(self, number: int):
        self.number = number

    def __repr__(self) -> str:
        return f"Packet({self.number})"
