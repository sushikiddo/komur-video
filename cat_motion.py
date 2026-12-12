"""The same illustrated rig drives the standalone album and studio entrance."""
from pathlib import Path


def entrance(first):
    start = float(first["start"])
    span = min(float(first["speech"]), 4.0)
    if span < 0.9:
        return "", ""
    rig = (Path(__file__).parent / "assets/komur-oyuncu.svg").read_text(encoding="utf8")
    # Namespace IDs so the regular presenter and stage remain independent.
    rig = rig.replace('<svg ', '<svg style="overflow:visible" ').replace('id="', 'id="actor-').replace('url(#', 'url(#actor-')
    actor = (f'<div id="actor" class="clip" data-start="{start}" data-duration="{span}" '
             'style="position:absolute;inset:auto 0 -275px auto;width:610px;height:1085px;'
             'z-index:7;pointer-events:none;overflow:visible">' + rig + '</div>')
    return actor, f"""
    tl.fromTo("#actor", {{y:865}}, {{y:0,duration:{span*.18},ease:"power3.out"}}, {start});
    tl.to("#actor-head", {{rotation:-12,svgOrigin:"360 627",duration:{span*.32}}}, {start+span*.15});
    tl.to("#actor .pupil", {{x:-14,y:-10,duration:{span*.09}}}, {start+span*.26});
    tl.to("#actor .eye", {{scaleY:.045,transformOrigin:"50% 50%",repeat:1,yoyo:true,duration:{span*.04}}}, {start+span*.37});
    tl.to("#actor-arm", {{rotation:69,svgOrigin:"185 707",duration:{span*.24},ease:"power2.out"}}, {start+span*.44});
    tl.to("#actor-wrist", {{rotation:29,svgOrigin:"187 850",duration:{span*.12},yoyo:true,repeat:1}}, {start+span*.57});
    tl.to("#actor", {{y:865,duration:{span*.2},ease:"power2.in"}}, {start+span*.8});
    """