from dataclasses import dataclass


@dataclass
class Metadata:
    """This class provides the Metadata Schema for Objects in the world, and the world itself."""

    name: str
    description: str
    author: str
