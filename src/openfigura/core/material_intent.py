"""Compile constrained material intent into Blender Principled inputs, without model code."""


def material_plan(intent, masks=()):
    if type(intent) is not dict or set(intent) != {"scope", "style", "clear", "bounce"}:
        raise ValueError("Expected scope, style, clear and bounce only")
    scope, style = intent["scope"], intent["style"]
    if scope not in ("all", "coat", "shoes") or style not in ("clay", "jelly"):
        raise ValueError("Unknown scope or style")
    if type(intent["clear"]) is not bool or type(intent["bounce"]) is not bool:
        raise ValueError("Expected boolean clear and bounce")
    if scope != "all" and scope not in masks:
        raise ValueError("Missing material mask: " + scope)
    clay = style == "clay"
    if clay and intent["clear"]:
        raise ValueError("Opaque clay preset cannot transmit light")
    return {
        "scope": scope, "motion_requested": intent["bounce"],
        "inputs": {
            "Metallic": 0, "Roughness": .84 if clay else .19,
            "Coat Weight": .015 if clay else .55, "Coat Roughness": .12,
            "Transmission Weight": .32 if intent["clear"] else 0,
            "IOR": 1.38, "Subsurface Weight": .04 if clay else .16,
            "Subsurface Scale": .008,
        },
    }
