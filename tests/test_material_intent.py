import pytest
from openfigura.core.material_intent import material_plan

BASE = dict(scope="all", style="jelly", clear=False, bounce=False)


@pytest.mark.parametrize("delta", [dict(scope="coat"), dict(scope="shoes"),
    dict(scope="hair"), dict(style="other"), dict(clear=1), dict(bounce="no"),
    dict(clear=True, style="clay"), dict(python="unexpected")])
def test_reject_invalid_or_unmapped(delta):
    with pytest.raises(ValueError):
        material_plan(BASE | delta)


def test_motion_and_material_are_independent():
    plan = material_plan(BASE | dict(scope="coat"), ["coat"])
    assert plan["scope"] == "coat"
    assert plan["inputs"]["Transmission Weight"] == 0
    assert material_plan(BASE | dict(bounce=True))["inputs"] == plan["inputs"]
    assert material_plan(BASE | dict(clear=True))["inputs"]["Transmission Weight"] > 0
    assert material_plan(BASE | dict(style="clay"))["inputs"]["Roughness"] > .8
    assert "Base Color" not in plan["inputs"]
