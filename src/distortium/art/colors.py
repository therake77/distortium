Color = tuple[int, int, int]


class Colors:
    '''Utilidades para derivar colores a partir de una paleta base.'''

    @staticmethod
    def shade(color : Color, amount : int) -> Color:
        '''Aclara (amount > 0) u oscurece (amount < 0) un color sumando ``amount`` a cada canal.'''
        return (
            max(0, min(255, color[0] + amount)),
            max(0, min(255, color[1] + amount)),
            max(0, min(255, color[2] + amount)),
        )

    @staticmethod
    def mix(a : Color, b : Color, t : float) -> Color:
        '''Mezcla lineal entre ``a`` (t = 0) y ``b`` (t = 1).'''
        return (
            round(a[0] + (b[0] - a[0]) * t),
            round(a[1] + (b[1] - a[1]) * t),
            round(a[2] + (b[2] - a[2]) * t),
        )
