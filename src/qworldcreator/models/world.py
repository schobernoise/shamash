from variable import Variable, Constant


class World:
    name: str
    description: str
    constants: list[Constant]
    variables: list[Variable]
