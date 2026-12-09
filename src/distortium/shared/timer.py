class Timer:
    '''Cuenta regresiva reutilizable: "¿pasó menos de ``duration`` desde el último ``start``?"'''

    duration : float
    remaining : float

    def __init__(self, duration : float) -> None:
        self.duration = duration
        self.remaining = 0.0

    def start(self) -> None:
        self.remaining = self.duration

    def stop(self) -> None:
        self.remaining = 0.0

    def update(self, dt : float) -> None:
        self.remaining = max(0.0, self.remaining - dt)

    @property
    def active(self) -> bool:
        return self.remaining > 0.0
