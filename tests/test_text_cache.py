'''El caché de texto tiene un límite y descarta lo que hace más que no se usa.'''
from distortium.render.text import TextCache
from distortium.shared.config import Config


def test_limit_evicts_the_least_recently_used(display):
    cache = TextCache(limit=3)
    first = cache.image("a", 20)
    cache.image("b", 20)
    cache.image("c", 20)
    assert cache.image("a", 20) is first            # usado otra vez: pasa al final
    cache.image("d", 20)
    assert cache.cached == 3
    assert cache.image("a", 20) is first            # "b" fue el descartado
    assert cache.cached == 3


def test_a_changing_text_does_not_grow_the_cache(display):
    cache = TextCache()
    for tenth in range(Config.TEXT_CACHE_LIMIT * 2):
        cache.image(f"{tenth / 10:.1f} s", 24)
    assert cache.cached == Config.TEXT_CACHE_LIMIT
