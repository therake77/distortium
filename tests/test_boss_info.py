'''Cada pelea dice quién es su jefe (BossInfo), para el HUD, el cartel de victoria y los desafíos.'''
import inspect

from distortium.bosses.boss_fight import BossFight
from distortium.bosses.boss_info import BossInfo
from distortium.bosses.tiger.tiger_fight import TigerFight


def test_info_is_part_of_every_fight():
    assert "info" in BossFight.__abstractmethods__
    assert not inspect.isabstract(TigerFight)


def test_tiger_info():
    info = TigerFight.INFO
    assert isinstance(info, BossInfo)
    assert info.proverb == "三人成虎"
    assert info.translation == "Tres personas hacen un tigre"
