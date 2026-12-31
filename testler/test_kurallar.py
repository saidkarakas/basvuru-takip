import json
from pathlib import Path

import pytest

from sunucu.kurallar import ozet, yapilacak

V = json.loads((Path(__file__).parent / "ornekler.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("o", V["yapilacak"], ids=lambda o: o["ad"])
def test_yapilacak(o):
    assert yapilacak(o["b"], V["bugun"]) == o["beklenen"]


@pytest.mark.parametrize("o", V["ozet"], ids=lambda o: o["ad"])
def test_ozet(o):
    assert ozet(o["liste"]) == o["beklenen"]
