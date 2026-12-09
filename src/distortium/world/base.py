

from distortium.entities.base import BaseEntity
from distortium.world.background.base import Background
from distortium.world.ground.ground import Ground


class World:

    entities : list[BaseEntity]
    background : Background
    ground : Ground

    def __init__(self) -> None:
        self.entities = []
