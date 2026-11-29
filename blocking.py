"""Finite mascot blocking: clear the explanatory stage and react on spoken beats."""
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
    wide=a.get('presentation')=='scene'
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
    lines=[rest_animation(scene),posture_animation(scene,cue=cue,reveal=reveal)]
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
