from __future__ import annotations

from abc import ABC


class State[T](ABC):
    '''Un estado de una máquina de estados (patrón State).

    ``T`` es el dueño (el tigre, el director de la pelea...). El estado decide en ``update`` si sigue
    (devuelve ``None``) o a cuál pasar (devuelve el siguiente). ``machine.time`` dice cuánto lleva
    el estado actual, así los estados no necesitan su propio cronómetro.
    '''

    NAME : str = "state"

    def enter(self, owner : T, machine : StateMachine[T]) -> None:
        pass

    def update(self, owner : T, machine : StateMachine[T], dt : float) -> State[T] | None:
        return None

    def exit(self, owner : T, machine : StateMachine[T]) -> None:
        pass


class StateMachine[T]:
    '''Máquina de estados genérica: un estado activo, transiciones con ``enter``/``exit`` y el tiempo en el estado.

    Las transiciones las piden los propios estados (devolviendo el siguiente en ``update``) o alguien
    de afuera con ``change`` (por ejemplo, el director de la pelea le ordena al tigre que caiga).
    '''

    owner : T
    state : State[T]
    time : float        # s desde que entró al estado actual

    def __init__(self, owner : T, initial : State[T]) -> None:
        self.owner = owner
        self.state = initial
        self.time = 0.0
        initial.enter(owner, self)

    def change(self, state : State[T]) -> None:
        self.state.exit(self.owner, self)
        self.state = state
        self.time = 0.0
        state.enter(self.owner, self)

    def update(self, dt : float) -> None:
        self.time += dt
        following = self.state.update(self.owner, self, dt)
        if following is not None:
            self.change(following)

    def is_in(self, kind : type[State[T]]) -> bool:
        return isinstance(self.state, kind)
