"""Small pointer state machine, decoupled from Qt for regression testing."""
from dataclasses import dataclass

@dataclass
class PointerGesture:
    button: str
    start: tuple[int, int]
    threshold: int = 8
    dragged: bool = False
    last: tuple[int, int] | None = None

    def move(self, pos):
        """Classify a motion, returning its pan increment in viewport pixels."""
        if not self.dragged:
            distance = abs(pos[0] - self.start[0]) + abs(pos[1] - self.start[1])
            if distance < max(1, self.threshold):
                return (0, 0)
            self.dragged = True
        previous = self.last if self.last is not None else self.start
        self.last = pos
        if self.button not in ('left', 'middle'):
            return (0, 0)
        return pos[0] - previous[0], pos[1] - previous[1]

    def finish(self, pos):
        """A release can itself be the first event beyond the drag threshold."""
        delta = self.move(pos)
        click = self.button if not self.dragged and self.button in ('left','right') else None
        return delta, click
