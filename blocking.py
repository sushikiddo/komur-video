"""Finite mascot blocking: clear the explanatory stage and react on spoken beats."""
import layouts
import supporting

MODES=('anlat','goster','sor','tepki','yaklas','gec')
JOINTS=(('arm-left','105 360'),('arm-right','295 360'),('leg-left','155 510'),('leg-right','245 510'))


def validate(cfg):
    result=[]
    scenes=cfg.get('scenes',[]) if isinstance(cfg,dict) else []
    for s in scenes if isinstance(scenes,list) else []:
        if isinstance(s,dict) and 'blocking' in s and s['blocking'] not in MODES:
            result.append(f"HATA: [{s.get('id','?')}] blocking bilinmiyor; {', '.join(MODES)} kullan.")
    return result


def keys(scene,index):
    mode=scene.get('blocking')
    if mode not in MODES:return []
    start=scene['start']; speech=scene['speech']
    a=scene.get('support',{})
    cue=supporting.word_time(scene,a.get('at_word'),min(.8,speech*.2))
    reveal=supporting.word_time(scene,a.get('reveal_word'),speech*.6)
    finish=scene['start']+scene['dur']
    span=max(0.,finish-start)
    cue=start+min(max(cue-start,0),span*.95)
    reveal=start+min(max(reveal-start,cue-start),span*.97)
    def key(t,x,y,scale,flip):return {'time':round(t,4),'x':x,'y':y,'scale':scale,'flip':flip}
    # Sahnenin kendi kartı (zincir, rakam...) varken Kömür köşeye tırmanırsa kartın üstüne biner;
    # geniş görseldeki gibi aşağıda kalıp oradan gösterir.
    wide=a.get('presentation')=='scene' or (not a and layouts.has_card(scene))
    # A new sentence is not a reason to teleport to the other side. Wide media
    # keeps a stable presenter mark unless the author deliberately chooses one.
    left=scene.get('komur')=='sol' if wide else index%2==0
    if not wide and scene.get('komur') in ('sol','sag','kose'):
        left=scene['komur']=='sol'
    home=key(start,210 if left else 840,-80,.58,1 if left else -1)
    right=left if wide else left or bool(a)
    # Wide footage owns the whole upper stage; the mascot gestures from below it.
    side=key(cue,home['x'],-80,.58,home['flip']) if wide else key(cue,890 if right else 96,-1080,.32,-1 if right else 1)
    close=key(reveal,home['x']+(30 if left else -30),-80,.62,home['flip']) if wide else key(reveal,510,-50,.82,1)
    if wide and mode in ('anlat','sor','tepki'):
        return [home,key(cue,home['x'],home['y'],home['scale'],home['flip'])]
    if mode=='goster':return [home,side,key(reveal,side['x'],side['y'] if wide else side['y']-25,.58 if wide else .34,side['flip'])]
    if scene.get('tone') in ('ciddi','uzgun','sakin','fisilti') and mode in ('tepki','sor','yaklas'):
        # A human consequence merits a held reaction, not a comic recoil/zoom.
        return [home,key(cue,home['x']+(18 if left else -18),home['y'],home['scale'],home['flip'])]
    if mode=='gec':return [home,key(cue,840 if left else 210,-90,.6,-1 if left else 1)]
    if mode in ('sor','yaklas'):return [home,close]
    if mode=='tepki':return [home,key(cue,home['x']+(-40 if left else 40),-100,.52,home['flip']),close]
    return [home,key(cue,home['x']+(45 if left else -45),-95,.6,home['flip'])]


def animation(scene,index,first=False):
    result=[]
    poses=keys(scene,index)
    for i,k in enumerate(poses):
        props=f'x: {k["x"]-240}, y: {k["y"]}, scaleX: {k["scale"]*k["flip"]}, scaleY: {k["scale"]}, rotation: 0, transformOrigin: "50% 100%"'
        if i==0:result.append(f'tl.set("#komur", {{{props}}}, {k["time"]:.4f});')
        else:
            next_at=poses[i+1]['time'] if i+1<len(poses) else scene['start']+scene['dur']
            duration=min(.55,max(0,(next_at-k['time'])*.7))
            result.append(f'tl.to("#komur", {{{props}, duration: {duration:.4f}, ease: "power2.inOut"}}, {k["time"]:.4f});')
    result.append(gesture_animation(scene))
    return '\n'.join(result)


def _to(selector, props, at, end, duration=.3, ease="power2.out"):
    """Bound every pose to its scene, including sub-frame test/edited scenes."""
    duration=max(0.,min(duration,(end-at)*.8))
    return f'tl.to("{selector}", {{{props}, duration: {duration:.4f}, ease: "{ease}"}}, {at:.4f});'


def posture_animation(scene, mode=None, mood=None, cue=None, reveal=None):
    """A single finite take: eyes/head lead, torso follows, then the meaning holds.

    Feet and screen placement stay with the existing layout/stage owner. These
    nested groups only articulate the body above the hips, so a thoughtful lean
    never lifts both feet or conflicts with stage/object contact coordinates.
    """
    start=scene['start'];end=start+scene['dur'];span=max(0.,scene['dur'])
    if cue is None:
        poses=keys(scene,0)
        cue=poses[1]['time'] if len(poses)>1 else start+span*.2
    if reveal is None:
        support=scene.get('support',{})
        reveal=supporting.word_time(scene,support.get('reveal_word'),scene['speech']*.6)
    cue=max(start,min(cue,end));reveal=max(cue,min(reveal,end))
    mode=mode or scene.get('blocking','anlat')
    quiet=mood=='serious' or scene.get('tone') in ('ciddi','uzgun','sakin','fisilti')
    amount=.35 if quiet else .7 if scene.get('tone')=='gizemli' else 1.
    upper,head={
        'anlat':(1.2,-1.8),'goster':(2.0,-3.0),'sor':(-1.0,4.0),
        'tepki':(-2.2,3.0),'yaklas':(2.4,-4.5),'gec':(1.0,-1.5),
        'enter':(1.0,-2.0),'inspect':(2.5,-4.5),'point':(1.6,-2.8),
        'try':(1.4,-3.0),'react':(-2.2,3.0),'resolve':(.8,-1.5),
    }.get(mode,(1.,-2.))
    upper*=amount;head*=amount
    lead=start+(cue-start)*.35
    follow=start+(cue-start)*.6
    # Reverse a small amount before the action. This is anticipation, not a loop.
    lines=[f'tl.set("#komur-upper", {{x: 0, y: 0, rotation: 0, svgOrigin: "200 510"}}, {start:.4f});',
           f'tl.set("#komur-head", {{x: 0, y: 0, rotation: 0, svgOrigin: "200 320"}}, {start:.4f});']
    lines.append(_to('#komur-head',f'rotation: {-head*.3:.3f}, svgOrigin: "200 320"',lead,cue,.12,'sine.inOut'))
    lines.append(_to('#komur-upper',f'x: {upper*.6:.3f}, rotation: {-upper*.2:.3f}, svgOrigin: "200 510"',follow,cue,.15,'sine.inOut'))
    lines.append(_to('#komur-head',f'rotation: {head:.3f}, svgOrigin: "200 320"',cue,reveal,.22))
    body_at=min(reveal,cue+min(.08,(reveal-cue)*.2))
    lines.append(_to('#komur-upper',f'x: {upper:.3f}, rotation: {upper:.3f}, svgOrigin: "200 510"',body_at,reveal,.32,'sine.inOut'))
    # A small delayed settle leaves the final reaction readable and still.
    settle=min(end,reveal+min(.12,(end-reveal)*.15))
    lines.append(_to('#komur-head',f'rotation: {head*.35:.3f}, svgOrigin: "200 320"',settle,end,.42,'sine.inOut'))
    lines.append(_to('#komur-upper',f'x: {upper*.3:.3f}, rotation: {upper*.25:.3f}, svgOrigin: "200 510"',settle,end,.5,'sine.inOut'))
    return '\n'.join(lines)


def rest_animation(scene):
    start=scene['start'];end=start+scene['dur']
    lines=[f'tl.set("#{ident}", {{rotation: 0, svgOrigin: "{origin}"}}, {start:.4f});' for ident,origin in JOINTS]
    lines += [f'tl.set("#{ident}", {{x: 0, y: 0, rotation: 0, svgOrigin: "{origin}"}}, {start:.4f});'
              for ident,origin in (('komur-upper','200 510'),('komur-head','200 320'))]
    lines += expression_reset(start)
    return '\n'.join(lines)


_EXPRESSIONS = {
    'merakli':   dict(bl=(-7,-9),  br=(-2,5),   el=-7,  er=4,  ll=0.04, lr=0.14, cl=24, cr=24, ps=1.10, mouth='smirk',   wl=-3, wr=3,  tail=-10),
    'curious':   dict(bl=(-7,-9),  br=(-2,5),   el=-7,  er=4,  ll=0.04, lr=0.14, cl=24, cr=24, ps=1.10, mouth='smirk',   wl=-3, wr=3,  tail=-10),
    'saskin':    dict(bl=(-13,-5), br=(-13,5),  el=-11, er=11, ll=0.0,  lr=0.0,  cl=26, cr=26, ps=1.18, mouth='neutral', wl=-5, wr=5,  tail=-15),
    'surprised': dict(bl=(-13,-5), br=(-13,5),  el=-11, er=11, ll=0.0,  lr=0.0,  cl=26, cr=26, ps=1.18, mouth='neutral', wl=-5, wr=5,  tail=-15),
    'ciddi':     dict(bl=(4,10),   br=(4,-10),  el=-4,  er=4,  ll=0.28, lr=0.28, cl=26, cr=26, ps=0.90, mouth='serious', wl=1,  wr=-1, tail=4),
    'serious':   dict(bl=(4,10),   br=(4,-10),  el=-4,  er=4,  ll=0.28, lr=0.28, cl=26, cr=26, ps=0.90, mouth='serious', wl=1,  wr=-1, tail=4),
    'uzgun':     dict(bl=(2,-12),  br=(2,12),   el=-12, er=12, ll=0.26, lr=0.26, cl=26, cr=26, ps=0.94, mouth='serious', wl=2,  wr=-2, tail=8),
    'gizemli':   dict(bl=(3,8),    br=(-3,-4),  el=-5,  er=6,  ll=0.32, lr=0.18, cl=26, cr=26, ps=0.94, mouth='serious', wl=-2, wr=2,  tail=-6),
    'fisilti':   dict(bl=(2,6),    br=(2,-6),   el=-6,  er=6,  ll=0.26, lr=0.26, cl=24, cr=24, ps=0.96, mouth='serious', wl=-1, wr=1,  tail=-4),
    'alayci':    dict(bl=(-9,-11), br=(5,-9),   el=-8,  er=3,  ll=0.10, lr=0.36, cl=22, cr=26, ps=0.96, mouth='smirk',   wl=-2, wr=6,  tail=-9),
    'heyecanli': dict(bl=(-10,-4), br=(-10,4),  el=-9,  er=9,  ll=0.0,  lr=0.0,  cl=10, cr=10, ps=1.16, mouth='smile',   wl=-6, wr=6,  tail=-16),
    'gulerek':   dict(bl=(-6,-4),  br=(-6,4),   el=-6,  er=6,  ll=0.0,  lr=0.0,  cl=5,  cr=5,  ps=1.08, mouth='smile',   wl=-4, wr=4,  tail=-12),
    'pleased':   dict(bl=(-6,-4),  br=(-6,4),   el=-6,  er=6,  ll=0.0,  lr=0.0,  cl=7,  cr=7,  ps=1.08, mouth='smile',   wl=-4, wr=4,  tail=-12),
    'thinking':  dict(bl=(4,9),    br=(-5,-6),  el=-6,  er=5,  ll=0.28, lr=0.14, cl=26, cr=26, ps=0.95, mouth='serious', wl=1,  wr=-2, tail=-5),
    'sakin':     dict(bl=(-1,0),   br=(-1,0),   el=-2,  er=2,  ll=0.06, lr=0.06, cl=22, cr=22, ps=1.00, mouth='neutral', wl=-1, wr=1,  tail=-4),
}


def expression_reset(start):
    """Explicit neutral facial & tail state at scene cut; never touches #mouth or #pupils."""
    t = f'{start:.4f}'
    return [
        f'tl.set("#brow-left", {{y: 0, rotation: 0, svgOrigin: "140 154"}}, {t});',
        f'tl.set("#brow-right", {{y: 0, rotation: 0, svgOrigin: "260 154"}}, {t});',
        f'tl.set("#ear-left", {{rotation: 0, svgOrigin: "130 165"}}, {t});',
        f'tl.set("#ear-right", {{rotation: 0, svgOrigin: "270 165"}}, {t});',
        f'tl.set("#expr-lid-l", {{scaleY: 0, svgOrigin: "140 160"}}, {t});',
        f'tl.set("#expr-lid-r", {{scaleY: 0, svgOrigin: "260 160"}}, {t});',
        f'tl.set("#cheek-l", {{y: 26}}, {t});',
        f'tl.set("#cheek-r", {{y: 26}}, {t});',
        f'tl.set("#pupil-l", {{scaleX: 1, scaleY: 1, svgOrigin: "140 218"}}, {t});',
        f'tl.set("#pupil-r", {{scaleX: 1, scaleY: 1, svgOrigin: "260 218"}}, {t});',
        f'tl.set("#whiskers-l", {{rotation: 0, svgOrigin: "150 294"}}, {t});',
        f'tl.set("#whiskers-r", {{rotation: 0, svgOrigin: "250 294"}}, {t});',
        f'tl.set("#tail", {{rotation: 0, svgOrigin: "286 480"}}, {t});',
        f'tl.set("#mouth-neutral", {{opacity: 1}}, {t});',
        f'tl.set("#mouth-smile", {{opacity: 0}}, {t});',
        f'tl.set("#mouth-serious", {{opacity: 0}}, {t});',
        f'tl.set("#mouth-smirk", {{opacity: 0}}, {t});',
    ]


def _pick_expression(scene, mode=None, mood=None):
    if mood in _EXPRESSIONS:
        return _EXPRESSIONS[mood]
    tone = scene.get('tone')
    if tone in _EXPRESSIONS:
        return _EXPRESSIONS[tone]
    if not mode and __import__('layouts').layout_of(scene) == 'sinema':
        return _EXPRESSIONS['merakli']  # tonsuz sinema sahnesinde Kömür görsele ilgiyle bakar
    mode_fallback = {
        'sor': 'merakli', 'tepki': 'saskin', 'yaklas': 'gizemli',
        'goster': 'merakli', 'gec': 'heyecanli', 'anlat': 'sakin',
    }.get(mode or scene.get('blocking'), 'sakin')
    return _EXPRESSIONS[mode_fallback]


def expression_animation(scene, mode=None, mood=None, cue=None, reveal=None):
    """Finite, seek-safe facial & tail acting synchronized with cue and reveal beats."""
    start = scene['start']; end = start + scene['dur']; span = max(0., scene['dur'])
    if cue is None:
        poses = keys(scene, 0)
        cue = poses[1]['time'] if len(poses) > 1 else start + span * .18
    if reveal is None:
        support = scene.get('support', {})
        reveal = supporting.word_time(scene, support.get('reveal_word'), scene['speech'] * .6)
    cue = max(start, min(cue, end))
    reveal = max(cue, min(reveal, end))
    settle = min(end, reveal + min(.22, (end - reveal) * .3))
    expr = _pick_expression(scene, mode=mode, mood=mood)
    lines = []
    # Phase 1 (start -> cue): move into the scene's emotional expression
    lines.append(_to('#brow-left', f'y: {expr["bl"][0]}, rotation: {expr["bl"][1]}, svgOrigin: "140 154"', start, cue, .22))
    lines.append(_to('#brow-right', f'y: {expr["br"][0]}, rotation: {expr["br"][1]}, svgOrigin: "260 154"', start, cue, .22))
    lines.append(_to('#ear-left', f'rotation: {expr["el"]}, svgOrigin: "130 165"', start, cue, .2))
    lines.append(_to('#ear-right', f'rotation: {expr["er"]}, svgOrigin: "270 165"', start, cue, .2))
    lines.append(_to('#expr-lid-l', f'scaleY: {expr["ll"]}, svgOrigin: "140 160"', start, cue, .2))
    lines.append(_to('#expr-lid-r', f'scaleY: {expr["lr"]}, svgOrigin: "260 160"', start, cue, .2))
    lines.append(_to('#cheek-l', f'y: {expr["cl"]}', start, cue, .22))
    lines.append(_to('#cheek-r', f'y: {expr["cr"]}', start, cue, .22))
    lines.append(_to('#pupil-l', f'scaleX: {expr["ps"]}, scaleY: {expr["ps"]}, svgOrigin: "140 218"', start, cue, .2))
    lines.append(_to('#pupil-r', f'scaleX: {expr["ps"]}, scaleY: {expr["ps"]}, svgOrigin: "260 218"', start, cue, .2))
    lines.append(_to('#whiskers-l', f'rotation: {expr["wl"]}, svgOrigin: "150 294"', start, cue, .18))
    lines.append(_to('#whiskers-r', f'rotation: {expr["wr"]}, svgOrigin: "250 294"', start, cue, .18))
    lines.append(_to('#tail', f'rotation: {expr["tail"]}, svgOrigin: "286 480"', start, cue, .35, 'sine.inOut'))
    for shape in ('neutral', 'smile', 'serious', 'smirk'):
        lines.append(_to(f'#mouth-{shape}', f'opacity: {1 if shape == expr["mouth"] else 0}', start, cue, .12))
    # Phase 2 (reveal -> settle): expressive beat accent on ears, whiskers & tail
    if reveal < settle:
        lines.append(_to('#ear-left', f'rotation: {expr["el"] - 3}, svgOrigin: "130 165"', reveal, settle, .14))
        lines.append(_to('#ear-right', f'rotation: {expr["er"] + 3}, svgOrigin: "270 165"', reveal, settle, .14))
        lines.append(_to('#whiskers-l', f'rotation: {expr["wl"] - 3}, svgOrigin: "150 294"', reveal, settle, .14))
        lines.append(_to('#whiskers-r', f'rotation: {expr["wr"] + 3}, svgOrigin: "250 294"', reveal, settle, .14))
        lines.append(_to('#tail', f'rotation: {expr["tail"] * 0.4:.2f}, svgOrigin: "286 480"', reveal, settle, .22, 'sine.inOut'))
    # Phase 3 (settle -> end): relaxed hold
    if settle < end:
        lines.append(_to('#ear-left', f'rotation: {expr["el"] * 0.6:.2f}, svgOrigin: "130 165"', settle, end, .32, 'sine.inOut'))
        lines.append(_to('#ear-right', f'rotation: {expr["er"] * 0.6:.2f}, svgOrigin: "270 165"', settle, end, .32, 'sine.inOut'))
        lines.append(_to('#whiskers-l', f'rotation: {expr["wl"] * 0.5:.2f}, svgOrigin: "150 294"', settle, end, .32, 'sine.inOut'))
        lines.append(_to('#whiskers-r', f'rotation: {expr["wr"] * 0.5:.2f}, svgOrigin: "250 294"', settle, end, .32, 'sine.inOut'))
        lines.append(_to('#tail', f'rotation: {expr["tail"] * 0.75:.2f}, svgOrigin: "286 480"', settle, end, .4, 'sine.inOut'))
    return '\n'.join(lines)


def cinema_reactions(scene):
    """Sinema sahnesinde her kadraj kesmesinde Kömür görsele bakar ve küçük bir tepki verir."""
    import layouts
    if layouts.layout_of(scene)!='sinema' or scene.get('blocking'):return ''
    start=scene['start']; end=start+scene['dur']
    toward=-9 if layouts.komur_pos(scene) in ('sag','kose') else 9
    lines=[]
    for shot in layouts.shots_of(scene)[1:]:
        at=start+shot['at']
        if at>=end-.3:continue
        lines.append(f'tl.to("#pupils", {{x: {toward}, y: -6, duration: 0.12}}, {at:.3f});')
        lines.append(f'tl.to("#pupils", {{x: {toward}, y: 0, duration: 0.2}}, {at+.5:.3f});')
        lines.append(f'tl.to("#komur", {{y: -28, duration: 0.1, ease: "power2.out", yoyo: true, repeat: 1}}, {at:.3f});')
        lines.append(f'tl.to("#ears", {{rotate: {toward/3:.1f}, transformOrigin: "50% 100%", duration: 0.1, yoyo: true, repeat: 1}}, {at:.3f});')
    return '\n'.join(lines)


def gesture_animation(scene):
    """Meaningful, asymmetric paw gesture; gaze arrives before the paw."""
    mode=scene.get('blocking')
    if mode not in MODES:return ''
    poses=keys(scene,0)
    start=scene['start'];end=start+scene['dur']
    cue=poses[1]['time'] if len(poses)>1 else start
    reveal=supporting.word_time(scene,scene.get('support',{}).get('reveal_word'),scene['speech']*.6)
    reveal=max(cue,min(reveal,end))
    quiet=scene.get('tone') in ('ciddi','uzgun','sakin','fisilti')
    amount=.45 if quiet else 1.
    left,right={'goster':(0,-72),'sor':(24,-24),'tepki':(38,-38),
                'yaklas':(14,-14),'gec':(-12,12),'anlat':(6,-10)}[mode]
    # Keep an informative pointing arm clear; quiet mood suppresses the other flourishes.
    angles=(left*amount,right if mode=='goster' else right*amount)
    lines=[rest_animation(scene),posture_animation(scene,cue=cue,reveal=reveal),expression_animation(scene,cue=cue,reveal=reveal)]
    look=start+(cue-start)*.2
    lines.append(_to('#pupils',f'x: {5 if quiet else 8}, y: {-7 if scene.get("support",{}).get("presentation")=="scene" else 0}',look,cue,.16))
    for n,((ident,origin),angle) in enumerate(zip(JOINTS[:2],angles)):
        at=cue if n else min(reveal,cue+min(.08,(reveal-cue)*.15))
        lines.append(_to('#'+ident,f'rotation: {angle:g}, svgOrigin: "{origin}"',at,reveal,.3))
    # One planted step instead of legs staying splayed for the whole scene.
    if mode=='gec':
        step=max(start,cue-min(.25,(cue-start)*.6))
        for ident,origin,angle in (('leg-left','155 510',-7),('leg-right','245 510',5)):
            lines.append(_to('#'+ident,f'rotation: {angle}, svgOrigin: "{origin}"',step,cue,.15))
            lines.append(_to('#'+ident,f'rotation: 0, svgOrigin: "{origin}"',cue,end,.2))
    # Hold the point while evidence appears; other gestures relax after the reveal.
    settle=min(end,reveal+min(.16,(end-reveal)*.15))
    if mode!='goster':
        for (ident,origin),angle in zip(JOINTS[:2],(2,-4)):
            lines.append(_to('#'+ident,f'rotation: {angle}, svgOrigin: "{origin}"',settle,end,.45,'sine.inOut'))
    lines.append(_to('#pupils','x: 0, y: 0',settle,end,.3,'sine.inOut'))
    lines.append(_to('#ears',f'rotation: {-1 if quiet else -3}, svgOrigin: "200 170"',cue,reveal,.22))
    lines.append(_to('#ears','rotation: 0, svgOrigin: "200 170"',settle,end,.4,'sine.inOut'))
    return '\n'.join(lines)
