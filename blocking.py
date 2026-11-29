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
    span=max(.01,finish-start)
    cue=start+min(max(cue-start,span*.15),span*.55)
    reveal=start+min(max(reveal-start,span*.6),span*.85)
    def key(t,x,y,scale,flip):return {'time':round(t,4),'x':x,'y':y,'scale':scale,'flip':flip}
    left=index%2==0
    home=key(start,210 if left else 840,-80,.58,1 if left else -1)
    wide=a.get('presentation')=='scene'
    right=left if wide else left or bool(a)
    # Wide footage owns the whole upper stage; the mascot gestures from below it.
    side=key(cue,820 if right else 220,-100,.58,-1 if right else 1) if wide else key(cue,890 if right else 96,-1080,.32,-1 if right else 1)
    close=key(reveal,510,-50,.82,1)
    if mode=='goster':return [home,side,key(reveal,side['x'],side['y']-(5 if wide else 25),.6 if wide else .34,side['flip'])]
    if mode=='gec':return [home,key(cue,840 if left else 210,-90,.6,-1 if left else 1)]
    if mode in ('sor','yaklas'):return [home,close]
    if mode=='tepki':return [home,key(cue,home['x']+(-40 if left else 40),-100,.52,home['flip']),close]
    return [home,key(cue,home['x']+(45 if left else -45),-95,.6,home['flip'])]


def animation(scene,index,first=False):
    result=[]
    for i,k in enumerate(keys(scene,index)):
        props=f'x: {k["x"]-240}, y: {k["y"]}, scaleX: {k["scale"]*k["flip"]}, scaleY: {k["scale"]}, transformOrigin: "50% 100%"'
        if first and i==0:result.append(f'tl.set("#komur", {{{props}}}, {k["time"]:.4f});')
        else:
            duration=min(.55,max(.01,(scene['start']+scene['dur']-k['time'])*.7))
            result.append(f'tl.to("#komur", {{{props}, duration: {duration:.4f}, ease: "power2.inOut"}}, {k["time"]:.4f});')
        result.append(f'tl.to("#pupils", {{x: {-8 if k["flip"]<0 else 8}, duration: 0.2}}, {k["time"]:.4f});')
    result.append(gesture_animation(scene))
    return '\n'.join(result)


def rest_animation(scene):
    return '\n'.join(f'tl.to("#{ident}", {{rotation: 0, svgOrigin: "{origin}", duration: {min(.18,scene["dur"]*.15):.4f}}}, {scene["start"]:.4f});' for ident,origin in JOINTS)


def gesture_animation(scene):
    """Small paw gestures share the scene's finite word-based movement cues."""
    mode=scene.get('blocking')
    if mode not in MODES:return ''
    poses=keys(scene,0)
    start=scene['start']; end=start+scene['dur']
    cue=poses[1]['time'] if len(poses)>1 else start
    left,right={'goster':(0,-72),'sor':(24,-24),'tepki':(38,-38),
                'yaklas':(14,-14),'gec':(-12,12),'anlat':(6,-10)}[mode]
    lines=[rest_animation(scene)]
    angles=(left,right,-7 if mode=='gec' else 0,7 if mode=='gec' else 0)
    for (ident,origin),angle in zip(JOINTS,angles):
        lines.append(f'tl.to("#{ident}", {{rotation: {angle}, svgOrigin: "{origin}", duration: {min(.35,max(.01,(end-cue)*.4)):.4f}, ease: "power2.out"}}, {cue:.4f});')
    return '\n'.join(lines)
