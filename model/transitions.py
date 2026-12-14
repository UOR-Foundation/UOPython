"""Methods that change their object by calling another method that does, as a statement."""


class Counter:
    def __init__(self, start: int):
        self.total = start
        self.events = 0

    def record(self, amount: int) -> None:
        self.total += amount
        self.events += 1

    def record_twice(self, amount: int) -> None:
        self.record(amount)
        self.record(amount * 2)

    def bump(self) -> None:
        if self.total > 2:
            self.record(1)
        self.events += 10

    def loop(self, n: int) -> None:
        for _ in range(n):
            self.record(1)
