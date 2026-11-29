"""Original story sets and finite, word-anchored Kömür performances.

The containing scene owns visibility. All poses are explicit on the root GSAP
timeline, so jumping directly to an arbitrary frame needs no playback history.
"""
from __future__ import annotations

import html
import json
import math
import re

import narration
import brand
import blocking

SETS = ('space', 'desk', 'street', 'workshop', 'abstract')
PROPS = ('rocket', 'wall', 'lamp', 'phone', 'file', 'box', 'balloon', 'none', 'battery', 'magnet', 'gear', 'scale', 'globe')
ACTIONS = ('enter', 'inspect', 'point', 'try', 'react', 'resolve')
EMOTIONS = ('curious', 'thinking', 'surprised', 'pleased', 'serious')
SHOTS = ('wide', 'medium', 'close')
_FIELDS = dict(set=SETS, prop=PROPS, action=ACTIONS, emotion=EMOTIONS, shot=SHOTS)
_LABELS = dict(rocket='roket', wall='geçitli duvar', lamp='masa lambası',
               phone='telefon', file='dosya', box='kutu', balloon='balon', none='açık yol',
               battery='pil ve devre', magnet='mıknatıs ve demir parçası', gear='birbirine geçen dişliler',
               scale='iki kefeli terazi', globe='Dünya modeli')
_WORLD_LABELS = dict(space='Ay yüzeyi', desk='çalışma masası', street='sokak',
                     workshop='atölye', abstract='hayali renkli arazi')
_ZOOM = {'wide': .84, 'medium': 1., 'close': 1.18}
_PALETTES = {'space': ('#17223f', '#c7c0b1'), 'desk': ('#e7dfcc', '#bc885e'),
             'street': ('#e1dfcf', '#c6c4b7'), 'workshop': ('#c7cfbf', '#b2b6a6'),
             'abstract': ('#e8d3bf', '#d5b691')}


def validate(cfg):
    errors = []
    scenes = cfg.get('scenes', []) if isinstance(cfg, dict) else []
    for scene in scenes if isinstance(scenes, list) else []:
        if not isinstance(scene, dict) or 'stage' not in scene:
            continue
        sid = scene.get('id', '?')
        def error(message): errors.append(f'HATA: [{sid}] sahne yönetimi: {message}')
        stage = scene['stage']
        if not isinstance(stage, dict):
            error('stage nesne olmalı.'); continue
        for key, choices in _FIELDS.items():
            if not isinstance(stage.get(key), str) or stage[key] not in choices:
                error(f'{key}: {"/".join(choices)} olmalı.')
        text = scene.get('text', '')
        count = len(narration.words(text)) if isinstance(text, str) else 0
        for key in ('at_word', 'reveal_word'):
            if key in stage and (type(stage[key]) is not int or not 1 <= stage[key] <= count):
                error(f'{key} 1–{count} arası kelime numarası olmalı.')
        at, reveal = stage.get('at_word', 1), stage.get('reveal_word', count)
        if type(at) is int and type(reveal) is int and at > reveal:
            error('reveal_word at_word öncesinde olamaz.')
        if 'caption' in stage:
            caption = stage['caption']
            if not isinstance(caption, str) or not caption.strip() or len(caption) > 140:
                error('caption boş olmayan en fazla 140 karakterlik metin olmalı.')
        if 'object_id' in stage and (not isinstance(stage['object_id'],str) or not re.fullmatch(r'[a-z][a-z0-9-]{0,47}',stage['object_id'])):
            error('object_id 1–48 karakterlik küçük harf/tireli nesne kimliği olmalı.')
        if 'reset' in stage and type(stage['reset']) is not bool:
            error('reset true/false olmalı.')
        if 'camera_reason' in stage and (not isinstance(stage['camera_reason'],str) or not stage['camera_reason'].strip() or len(stage['camera_reason'])>200):
            error('camera_reason 1–200 karakterlik kadraj gerekçesi olmalı.')
    return errors


def prepare(cfg):
    """Derive seek-safe state; explicit object IDs opt in without changing old films."""
    previous = None
    for scene in cfg.get('scenes',[]):
        scene.pop('_stage_continuity',None)
        stage = _stage(scene)
        if not stage or not stage.get('object_id'):
            previous = None
            continue
        same = bool(previous and previous['stage']['object_id']==stage['object_id']
                    and previous['stage']['set']==stage['set'] and previous['stage']['prop']==stage['prop']
                    and not stage.get('reset',False))
        initial = previous['_stage_continuity']['final'] if same else False
        changing = ('try','resolve') if stage['prop']=='battery' else ('try','resolve','enter')
        final = initial or stage['action'] in changing
        scene['_stage_continuity']={'initial':initial,'final':final,'same_object':same}
        previous=scene
    return cfg


def continuity_warnings(cfg):
    warnings=[];previous=None
    for scene in cfg.get('scenes',[]):
        stage=_stage(scene)
        if not stage or not stage.get('object_id'):
            previous=None;continue
        if previous and stage['object_id']==previous['object_id'] and not stage.get('reset'):
            if stage['set']!=previous['set'] or stage['prop']!=previous['prop']:
                warnings.append(f"UYARI: [{scene.get('id','?')}] aynı nesnenin set/türü değişti; sürekliliği açıkla veya reset kullan.")
            if stage['shot']!=previous['shot'] and not stage.get('camera_reason'):
                warnings.append(f"UYARI: [{scene.get('id','?')}] kadraj değişiminin camera_reason gerekçesi yok.")
        previous=stage
    return warnings


def _stage(scene):
    a = scene.get('stage') if isinstance(scene, dict) else None
    if not isinstance(a, dict): return None
    if any(not isinstance(a.get(k), str) or a[k] not in v for k, v in _FIELDS.items()): return None
    return a


def _number(value, default):
    return float(value) if type(value) in (int, float) and math.isfinite(value) else default


def beats(scene):
    """Shared word-clock anchors: scene start, contact, reveal, scene end."""
    start = max(0., _number(scene.get('start'), 0.))
    span = max(.0001, _number(scene.get('dur'), 1.))
    end = start + span
    stage = _stage(scene) or {}
    def anchor(key, fraction):
        n = stage.get(key)
        words = scene.get('wt', [])
        if type(n) is int and isinstance(words, list) and 1 <= n <= len(words):
            word = words[n - 1]
            if isinstance(word, (tuple, list)) and len(word) >= 2:
                return min(end - span * .025, max(start, _number(word[1], start + span * fraction)))
        return start + span * fraction
    cue = anchor('at_word', .22)
    reveal = max(cue, anchor('reveal_word', .62))
    return start, cue, reveal, end


def _selector(scene):
    # Escape the CSS identifier as well as the surrounding JavaScript string.
    ident = ''.join(c if c.isascii() and (c.isalnum() or c in '-_') else f'\\{ord(c):x} '
                    for c in str(scene.get('id', 'scene')))
    return f'#sc-{ident} .story-stage'


def _js(method, selector, props, at):
    return f'tl.{method}({json.dumps(selector, ensure_ascii=True)}, {{{props}}}, {at:.4f});'


def _to(selector, props, at, end, nominal=.35, ease='power2.out'):
    duration = max(0., min(nominal, (end - at) * .8))
    return _js('to', selector, f'{props}, duration: {duration:.4f}, ease: "{ease}"', at)


_SETS = {
    'space': '''<path d="M0 0H900V560H0Z" fill="#17223f"/>
      <g fill="#f5eac8"><circle cx="82" cy="66" r="3"/><circle cx="230" cy="110" r="2"/><circle cx="368" cy="40" r="3"/><circle cx="510" cy="90" r="2"/><circle cx="810" cy="72" r="3"/><path d="M430 150v18m-9-9h18" stroke="#f5eac8" stroke-width="2"/></g>
      <circle cx="135" cy="200" r="88" fill="#8babc0"/><path d="M72 140Q170 145 188 249Q105 285 62 223" fill="#6f8ba6"/>
      <path class="stage-ground" d="M0 460Q390 395 900 468V560H0Z" fill="#c7c0b1"/>
      <ellipse cx="120" cy="487" rx="70" ry="13" fill="#aaa797"/><ellipse cx="820" cy="500" rx="48" ry="10" fill="#aaa797"/>
      <path d="M33 530L50 517L67 532M370 473L380 464L400 478" stroke="#999c96" stroke-width="4" fill="none"/>''',
    'desk': '''<path d="M0 0H900V560H0Z" fill="#e7dfcc"/>
      <path d="M40 0V335H315V0" fill="#b6ccce" stroke="#f8f4e7" stroke-width="16"/><path d="M177 0V335M40 172H315" stroke="#f8f4e7" stroke-width="12"/>
      <path d="M0 382L900 342V560H0Z" fill="#bc885e"/><path d="M0 442L900 403M0 502L900 463" stroke="#aa764f" stroke-width="3"/>
      <path class="stage-ground" d="M0 520H900" stroke="#8e603f" stroke-width="7"/>
      <g stroke="#4e5558" stroke-width="5"><path d="M72 374V322H139V375" fill="#e8d5ac"/><path d="M139 333Q174 325 169 350Q164 369 140 358" fill="none"/></g>
      <path d="M190 362H330V382H190Z" fill="#667e77"/><path d="M203 340H320V359H203Z" fill="#b26350"/><path d="M211 345H314" stroke="#eadfc5" stroke-width="7"/>''',
    'street': '''<path d="M0 0H900V560H0Z" fill="#e1dfcf"/>
      <path d="M0 30H270V402H0Z" fill="#b8917b"/><path d="M305 0H900V402H305Z" fill="#a8b9b7"/>
      <g fill="#526c77" stroke="#efeadc" stroke-width="8"><path d="M50 82H145V192H50Z"/><path d="M365 52H468V170H365Z"/><path d="M778 80H867V193H778Z"/></g>
      <path d="M198 220H268V403H198Z" fill="#536c66"/><circle cx="248" cy="320" r="5" fill="#dbc99a"/>
      <path d="M0 402H900V560H0Z" fill="#c6c4b7"/><path class="stage-ground" d="M0 520H900" stroke="#989f9b" stroke-width="10"/>
      <path d="M0 545H900V560H0" fill="#667277"/><path d="M45 500V357M20 357H70" stroke="#536364" stroke-width="10" stroke-linecap="round"/>
      <path d="M330 430L390 410M110 470L170 450" stroke="#eeead8" stroke-width="14"/>''',
    'workshop': '''<path d="M0 0H900V560H0Z" fill="#c7cfbf"/>
      <path d="M36 34H400V305H36Z" fill="#9ba998" stroke="#6d8075" stroke-width="7"/>
      <g fill="#75877a"><circle cx="75" cy="77" r="4"/><circle cx="155" cy="77" r="4"/><circle cx="235" cy="77" r="4"/><circle cx="315" cy="77" r="4"/><circle cx="75" cy="265" r="4"/><circle cx="155" cy="265" r="4"/><circle cx="235" cy="265" r="4"/><circle cx="315" cy="265" r="4"/></g>
      <path d="M109 110V230" stroke="#b58158" stroke-width="17"/><path d="M79 109H145V139H79Z" fill="#4b6266"/>
      <path d="M220 116L270 216M245 103L195 129" stroke="#53676b" stroke-width="14" stroke-linecap="round"/>
      <path d="M0 386H900V560H0Z" fill="#b2b6a6"/><path d="M12 340H380V365H12Z" fill="#a67850"/><path d="M44 366V455M345 366V455" stroke="#6c7b71" stroke-width="15"/>
      <path class="stage-ground" d="M0 520H900" stroke="#929e90" stroke-width="5"/>
      <path d="M60 482H160M270 470L300 488" stroke="#d5d8c6" stroke-width="5"/>''',
    'abstract': '''<path d="M0 0H900V560H0Z" fill="#e8d3bf"/>
      <circle cx="160" cy="125" r="80" fill="#db9b76"/><path d="M0 340Q160 220 350 338T900 300V560H0Z" fill="#b5bfb2"/>
      <path d="M0 425Q250 330 470 430T900 390V560H0Z" fill="#8faaa3"/>
      <path class="stage-ground" d="M0 520Q450 480 900 520V560H0Z" fill="#d5b691"/>
      <path d="M35 486L70 410L107 487Z" fill="#7e9892"/><path d="M810 471L838 400L871 471Z" fill="#7e9892"/>
      <path d="M95 534Q290 510 410 535" fill="none" stroke="#b68e73" stroke-width="5"/>''',
}


_PILOT = '''<g class="stage-pilot"><path d="M617 167L613 121L642 144M664 144L690 121L686 167" fill="#171a23"/>
  <ellipse cx="651" cy="174" rx="42" ry="36" fill="#171a23"/><g fill="#e3e867"><ellipse cx="635" cy="174" rx="11" ry="13"/><ellipse cx="668" cy="174" rx="11" ry="13"/></g><g fill="#11151c"><ellipse cx="637" cy="174" rx="5" ry="9"/><ellipse cx="670" cy="174" rx="5" ry="9"/></g><path d="M651 140l3 7h8l-6 5 2 7-7-4-7 4 2-7-6-5h8Z" fill="#ffd43b"/><path d="M645 193q6 8 12 0" fill="none" stroke="#fff4dc" stroke-width="3"/></g>'''

_PROPS = {
    'rocket': f'''<g class="stage-object"><g class="stage-consequence"><path d="M610 462Q618 518 650 550Q683 515 690 462" fill="#e3a346"/><path d="M631 465L650 524L671 465" fill="#fff0ae"/></g>
      <path d="M590 340L551 452L602 434M710 340L749 452L698 434" fill="#b75c48" stroke="#633f3b" stroke-width="5"/>
      <path d="M590 420V181Q590 100 650 51Q710 100 710 181V420Z" fill="#ebe5d3" stroke="#4d6065" stroke-width="6"/>
      <path d="M605 112Q627 73 650 51Q677 76 696 112Z" fill="#b75c48"/>
      <path d="M589 395H711V427H589Z" fill="#b75c48" stroke="#4d6065" stroke-width="5"/>
      <circle cx="650" cy="175" r="52" fill="#435e70" stroke="#8b9c9b" stroke-width="12"/>{_PILOT}
      <path class="stage-door" d="M617 384V292Q650 262 683 292V384Z" fill="#869c9a" stroke="#4d6065" stroke-width="5"/><circle cx="670" cy="335" r="7" fill="#e8d7ab"/>
      <path d="M600 437H700L692 463H608Z" fill="#4d6065"/>
      <path d="M573 510H727" stroke="#627579" stroke-width="10" stroke-linecap="round"/></g>''',
    'wall': '''<g class="stage-object"><path d="M520 510V112H823V510Z" fill="#bc8c73" stroke="#725e52" stroke-width="6"/>
      <path d="M520 185H823M520 255H823M520 325H823M520 395H823M585 112V185M731 112V185M653 185V255M585 255V325M731 255V325M653 325V395" stroke="#d7b49a" stroke-width="7"/>
      <path d="M592 510V321Q651 240 712 321V510Z" fill="#405960"/>
      <g class="stage-consequence"><path d="M602 510V326Q651 259 702 326V510Z" fill="#e6dcae"/><path d="M610 510L650 386L690 510" fill="#a9bc9d"/></g>
      <path class="stage-door" d="M593 510V322Q651 241 711 322V510Z" fill="#6d8a7b" stroke="#435c55" stroke-width="5"/><circle cx="687" cy="411" r="8" fill="#d9c593"/></g>''',
    'lamp': '''<g class="stage-object"><path class="stage-consequence" d="M592 232L477 510H820L706 232Z" fill="#ffe3a1" fill-opacity=".48"/>
      <ellipse cx="652" cy="500" rx="91" ry="17" fill="#526966"/><path d="M652 490V352L705 264" fill="none" stroke="#526966" stroke-width="19" stroke-linecap="round"/>
      <circle cx="652" cy="350" r="18" fill="#b0bdb0" stroke="#526966" stroke-width="6"/>
      <path class="stage-shade" d="M592 230L621 133H679L708 230Z" fill="#bd6f4c" stroke="#6d5e50" stroke-width="6"/>
      <ellipse cx="650" cy="230" rx="57" ry="11" fill="#e5c799"/><ellipse class="stage-consequence" cx="650" cy="231" rx="26" ry="12" fill="#fff4b6"/>
      <path class="stage-switch" d="M640 325H661V342H640Z" fill="#d7b480" stroke="#526966" stroke-width="3"/><path d="M729 501Q780 522 795 498" stroke="#526966" stroke-width="5" fill="none"/></g>''',
    'phone': '''<g class="stage-object"><path d="M585 506L604 464H716L740 506Z" fill="#647c79"/>
      <rect x="591" y="161" width="138" height="326" rx="22" fill="#384d58" stroke="#223740" stroke-width="6"/>
      <rect x="603" y="181" width="114" height="277" rx="11" fill="#97aaa8"/><path d="M640 172H681" stroke="#d4d9c8" stroke-width="5" stroke-linecap="round"/>
      <g class="stage-consequence"><rect x="603" y="181" width="114" height="277" rx="11" fill="#e8ddb8"/><path d="M635 312Q650 294 671 312L685 331Q661 354 636 331Z" fill="#6f9284"/><path d="M555 273Q538 307 555 339M765 273Q783 307 765 339" fill="none" stroke="#e6c27d" stroke-width="8" stroke-linecap="round"/></g>
      <circle cx="660" cy="471" r="6" fill="#adbdad"/></g>''',
    'file': '''<g class="stage-object"><path d="M540 232H600L624 254H786V503H540Z" fill="#b78c54" stroke="#795f45" stroke-width="6"/>
      <g class="stage-consequence"><path d="M571 200L736 216L720 464L555 450Z" fill="#f2eddd" stroke="#aba68d" stroke-width="4"/><path d="M594 249L701 259M590 277L708 288M587 306L697 317" stroke="#9ba99f" stroke-width="8"/><path d="M608 364l21 23 47-53" fill="none" stroke="#688f79" stroke-width="10"/></g>
      <path class="stage-flap" d="M540 296H786L763 503H520Z" fill="#d8b776" stroke="#795f45" stroke-width="6"/><path d="M570 327H650" stroke="#eee0b6" stroke-width="9"/></g>''',
    'box': '''<g class="stage-object"><path d="M550 325L650 280L774 325L673 372Z" fill="#a5794c" stroke="#775b41" stroke-width="5"/>
      <g class="stage-consequence"><path d="M592 335V258H700V335" fill="#a4b9a0" stroke="#587b70" stroke-width="5"/><path d="M625 258V337" stroke="#dbe5bb" stroke-width="13"/><path d="M625 258Q574 238 588 215Q611 204 625 258Q647 202 667 218Q686 243 625 258" fill="none" stroke="#dbe5bb" stroke-width="10"/></g>
      <path d="M550 325L673 372V515L550 464Z" fill="#c3915d" stroke="#775b41" stroke-width="5"/><path d="M673 372L774 325V465L673 515Z" fill="#a8794d" stroke="#775b41" stroke-width="5"/>
      <path class="stage-flap" d="M550 325L650 280L774 325L673 372Z" fill="#d6b17b" stroke="#775b41" stroke-width="5"/><path d="M595 405L631 420V455L595 441Z" fill="#e8d3a8"/></g>''',
    'balloon': '''<g class="stage-object"><g class="stage-balloon"><path d="M650 300Q628 355 650 407Q670 459 646 511" fill="none" stroke="#5c6b66" stroke-width="4"/>
      <ellipse cx="650" cy="207" rx="83" ry="103" fill="#ba715d" stroke="#79584d" stroke-width="5"/><path d="M650 308L640 323H662Z" fill="#79584d"/><path d="M606 151Q583 178 598 207" stroke="#e4b49a" stroke-width="12" fill="none" stroke-linecap="round"/></g>
      <path class="stage-before" d="M625 511H670L679 523H617Z" fill="#607c73"/><g class="stage-consequence" fill="#e5d4a7"><path d="M735 193l9-19 5 20 20 6-21 5-8 18-4-20-17-7Z"/><path d="M556 126l5-12 5 12 12 4-12 4-5 12-5-12-12-4Z"/></g></g>''',
    'none': '''<g class="stage-object"><path d="M480 523Q578 482 730 504" stroke="#a58b70" stroke-width="6" fill="none" stroke-dasharray="18 18"/>
      <g class="stage-consequence"><path d="M658 510V339Q705 281 754 339V510" fill="none" stroke="#e5d8b1" stroke-width="18"/><path d="M680 510L707 402L735 510" fill="#b7c4a6" fill-opacity=".65"/></g></g>''',
}


_PROPS.update({
    'battery': '''<g class="stage-object"><rect x="565" y="275" width="135" height="200" rx="18" fill="#d5bc78" stroke="#435c55" stroke-width="6"/><path d="M605 260H660V275H605Z" fill="#435c55"/><path d="M632 300V335M615 318H649M615 445H649" stroke="#435c55" stroke-width="8"/><path class="stage-circuit-wire" d="M700 318H724M766 318H793V430H700" fill="none" stroke="#627b71" stroke-width="9"/><g fill="#e9d5ac" stroke="#435c55" stroke-width="4"><circle cx="724" cy="318" r="6"/><circle cx="766" cy="318" r="6"/></g><path class="stage-before" d="M724 318L758 285" fill="none" stroke="#435c55" stroke-width="9" stroke-linecap="round"/><circle cx="793" cy="370" r="29" fill="#8a9c92"/><g class="stage-consequence"><path class="stage-switch-closed" d="M724 318H766" fill="none" stroke="#435c55" stroke-width="9" stroke-linecap="round"/><rect x="583" y="348" width="99" height="72" rx="5" fill="#83b37d"/><circle cx="793" cy="370" r="29" fill="#ffe099"/><path d="M793 320V305M831 345L844 338M830 394L843 403" stroke="#ffe099" stroke-width="6"/></g></g>''',
    'magnet': '''<g class="stage-object"><path d="M567 290V400Q567 472 637 472Q707 472 707 400V290" fill="none" stroke="#a85f50" stroke-width="38"/><path d="M567 290V335M707 290V335" stroke="#b8c6bf" stroke-width="38"/><g class="stage-metal"><rect x="760" y="260" width="65" height="34" rx="4" fill="#71898b" stroke="#435c55" stroke-width="4"/></g><g class="stage-consequence" fill="none" stroke="#e8c580" stroke-width="4"><path d="M555 270Q637 190 719 270M578 260Q637 215 696 260" stroke-dasharray="8 8"/></g></g>''',
    'gear': '''<g class="stage-object" fill="#b0bdb1" stroke="#435c55" stroke-width="8"><g class="stage-gear-a"><circle cx="610" cy="365" r="70"/><path d="M610 273V302M610 428V457M518 365H547M673 365H702M545 300L565 320M655 410L675 430M545 430L565 410M655 320L675 300" stroke-width="22"/><circle cx="610" cy="365" r="18" fill="#e9d5ac"/></g><g class="stage-gear-b"><circle cx="756" cy="365" r="52"/><path d="M756 291V319M756 411V439M682 365H710M802 365H830" stroke-width="19"/><circle cx="756" cy="365" r="14" fill="#e9d5ac"/></g><path class="stage-consequence" d="M590 250L615 233L631 263M760 280L779 264L792 288" fill="none" stroke="#b87649"/></g>''',
    'scale': '''<g class="stage-object"><path d="M650 480V250M580 495H720" stroke="#516d65" stroke-width="13" stroke-linecap="round"/><g class="stage-beam"><path d="M545 285H755" stroke="#516d65" stroke-width="12"/><path d="M550 285L516 392H584ZM750 285L716 392H784Z" fill="#d9ba77" stroke="#6f775d" stroke-width="4"/><g class="stage-consequence"><rect x="525" y="359" width="48" height="32" fill="#ad7457"/><rect x="730" y="367" width="35" height="24" fill="#86a39a"/></g></g><circle cx="650" cy="285" r="14" fill="#d9ba77"/></g>''',
    'globe': '''<g class="stage-object"><path d="M650 461V500M586 509H714" stroke="#556f69" stroke-width="12"/><circle cx="650" cy="340" r="113" fill="#759eac" stroke="#435c55" stroke-width="6"/><g fill="none" stroke="#c4d2bd" stroke-width="3"><ellipse cx="650" cy="340" rx="55" ry="113"/><path d="M539 340H761M550 295Q650 330 750 295M550 385Q650 350 750 385"/></g><path d="M567 278L612 257L645 294L620 325L630 358L593 375L561 337Z M668 369L713 349L730 395L694 429Z" fill="#94ad77"/><g class="stage-consequence"><ellipse cx="650" cy="340" rx="152" ry="45" fill="none" stroke="#e8d098" stroke-width="5" transform="rotate(-25 650 340)"/><circle cx="788" cy="276" r="12" fill="#e8d098"/></g></g>''',
})


def theme_class(scene):
    stage = _stage(scene)
    return f'stage-theme-{stage["set"]}' if stage else ''


def markup(scene):
    a = _stage(scene)
    if not a: return ''
    label = f'Kömür, {_WORLD_LABELS[a["set"]]} içinde {_LABELS[a["prop"]]} ile etkileşiyor.'
    caption = brand.visible_caption(a.get('caption'))
    caption_html = f'<p class="stage-caption">{html.escape(caption)}</p>' if isinstance(caption, str) and caption.strip() else ''
    sky, floor = _PALETTES[a['set']]
    return (f'<div class="story-stage stage-set-{a["set"]} stage-prop-{a["prop"]} stage-shot-{a["shot"]}" role="img" aria-label="{html.escape(label, quote=True)}">'
            '<svg class="stage-art" viewBox="0 0 900 560" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
            f'<path d="M0 0H900V560H0Z" fill="{sky}"/><path d="M0 520H900V560H0Z" fill="{floor}"/>'
            f'<g transform="translate(-90 0) scale(1.2 1)">{_SETS[a["set"]]}</g>'
            f'<g class="stage-camera"><ellipse class="stage-shadow" cx="650" cy="514" rx="118" ry="12" fill="#263d40" fill-opacity=".18"/>{_PROPS[a["prop"]]}</g></svg>{caption_html}</div>')


def animation(scene):
    a = _stage(scene)
    if not a: return ''
    start, cue, reveal, end = beats(scene)
    sel = _selector(scene)
    zoom = _ZOOM[a['shot']]
    state=scene.get('_stage_continuity')
    initial=bool(state and state['initial'])
    prop, action = a['prop'], a['action']
    active = action in (('try','resolve') if prop=='battery' else ('enter','try','resolve'))
    lines = [_js('set', sel + ' .stage-camera', f'scale: {zoom}, svgOrigin: "450 520"', start),
             _js('set', sel + ' .stage-consequence, ' + sel + ' .stage-pilot', f'opacity: {1 if initial else 0}', start)]
    if brand.visible_caption(a.get('caption')):
        lines.append(_js('set', sel + ' .stage-caption', 'opacity: 0, y: 8', start))
    # Prop changes finish early enough to leave a readable still reaction.
    show_result=initial or active if prop=='battery' else state is None or state['final']
    if show_result:
        lines.append(_to(sel + ' .stage-consequence', 'opacity: 1, immediateRender: false', reveal, end, .22))
    if prop=='battery':
        lines.append(_js('set',sel+' .stage-before',f'opacity: {0 if initial else 1}',start))
        if active and not initial:
            lines.append(_to(sel+' .stage-before','opacity: 0',reveal,end,.1))
    # A direct seek into the second scene reconstructs the object's previous state.
    poses={'wall':('.stage-door','scaleX: .12, svgOrigin: "594 420"'),
           'file':('.stage-flap','rotation: -32, y: -40, svgOrigin: "550 325"'),
           'box':('.stage-flap','rotation: -32, y: -40, svgOrigin: "550 325"'),
           'balloon':('.stage-balloon','y: -74, x: 16, rotation: 5, svgOrigin: "650 300"'),
           'magnet':('.stage-metal','x: -108, y: -20'),
           'gear':('.stage-gear-a','rotation: 45, svgOrigin: "610 365"'),
           'scale':('.stage-beam','rotation: -9, svgOrigin: "650 285"')}
    if initial and prop in poses:
        target,props=poses[prop]
        lines.append(_js('set',sel+' '+target,props,start))
    if initial and prop=='gear':
        lines.append(_js('set',sel+' .stage-gear-b','rotation: -60, svgOrigin: "756 365"',start))
    if initial and prop=='balloon':
        lines.append(_js('set',sel+' .stage-before','opacity: 0',start))
    if prop in ('wall', 'rocket') and active:
        lines.append(_to(sel + ' .stage-door', 'scaleX: .12, svgOrigin: "594 420"', cue, reveal, .28))
    if prop == 'rocket' and action == 'enter':
        lines.append(_to(sel + ' .stage-pilot', 'opacity: 1, immediateRender: false', reveal, end, .18))
        lines.append(_to(sel + ' .stage-door', 'scaleX: 1, svgOrigin: "594 420"', reveal, end, .25))
    elif prop == 'rocket' and action == 'resolve':
        lines.append(_to(sel + ' .stage-object', 'y: -65', reveal, end, .65, 'power2.inOut'))
    elif prop in ('box', 'file') and active:
        lines.append(_to(sel + ' .stage-flap', 'rotation: -32, y: -40, svgOrigin: "550 325"', reveal, end, .35))
    elif prop == 'lamp' and active:
        lines.append(_to(sel + ' .stage-switch', 'y: 5', cue, reveal, .1))
    elif prop == 'balloon' and active:
        lines.append(_to(sel + ' .stage-balloon', 'y: -74, x: 16, rotation: 5, svgOrigin: "650 300"', reveal, end, .7, 'power2.inOut'))
        lines.append(_to(sel + ' .stage-before', 'opacity: 0', reveal, end, .1))
    elif prop == 'phone' and active:
        lines.append(_to(sel + ' .stage-object', 'rotation: -4, svgOrigin: "660 500"', cue, reveal, .14))
        lines.append(_to(sel + ' .stage-object', 'rotation: 0, svgOrigin: "660 500"', reveal, end, .2))
    elif prop in ('magnet','gear','scale') and active and not initial:
        target,props=poses[prop]
        lines.append(_to(sel+' '+target,props,reveal,end,.55,'power2.inOut'))
        if prop=='gear':
            lines.append(_to(sel+' .stage-gear-b','rotation: -60, svgOrigin: "756 365"',reveal,end,.55,'power2.inOut'))
    if brand.visible_caption(a.get('caption')):
        lines.append(_to(sel + ' .stage-caption', 'opacity: 1, y: 0, immediateRender: false', reveal, end, .24))
    return '\n'.join(lines)


_JOINTS = (('arm-left', '105 360'), ('arm-right', '295 360'),
           ('leg-left', '155 510'), ('leg-right', '245 510'))
_EMOTION = {
    'curious': dict(ears=-5, pupils=8, eye=1.03, lid=.0, mouth=1.0, tilt=-3),
    'thinking': dict(ears=7, pupils=-5, eye=.94, lid=.23, mouth=.65, tilt=5),
    'surprised': dict(ears=-9, pupils=1, eye=1.12, lid=.0, mouth=1.65, tilt=-5),
    'pleased': dict(ears=3, pupils=3, eye=.97, lid=.13, mouth=1.15, tilt=2),
    'serious': dict(ears=0, pupils=8, eye=.96, lid=.30, mouth=.7, tilt=0),
}


def reset_animation(scene):
    """Restore expression/joints at a cut to a legacy or blocking scene.

    Position and scale belong to the caller's legacy layout branch. In
    particular, leave mouth scaleY untouched: the audio envelope owns it.
    """
    start = max(0., _number(scene.get('start'), 0.))
    lines = [_js('set', '#komur', 'opacity: 1, rotation: 0', start),
             _js('set', '#pupils', 'x: 0, y: 0, scaleX: 1, scaleY: 1', start),
             _js('set', '#eyes', 'scaleX: 1, scaleY: 1, svgOrigin: "200 215"', start),
             _js('set', '#ears', 'rotation: 0, svgOrigin: "200 170"', start),
             _js('set', '#komur .lid', 'scaleY: 0, transformOrigin: "50% 0%"', start),
             _js('set', '#mouth', 'scaleX: 1, transformOrigin: "50% 50%"', start)]
    lines += [_js('set', '#' + ident, f'rotation: 0, svgOrigin: "{origin}"', start) for ident, origin in _JOINTS]
    lines += [_js('set', '#' + ident, f'x: 0, y: 0, rotation: 0, svgOrigin: "{origin}"', start)
              for ident, origin in (('komur-upper', '200 510'), ('komur-head', '200 320'))]
    lines += blocking.expression_reset(start)
    return '\n'.join(lines)


def mascot_animation(scene, index, first=False):
    """Global rig in a stable ground plane (1080×1920, width 480px).

    Owns opacity, x/y, scaleX/Y, rotation; ears, pupils, eyes, lids,
    mouth scaleX and the four limbs. Mouth scaleY belongs to lip sync.
    The legacy branch must restore all of these on its next scene cut.
    """
    a = _stage(scene)
    if not a: return ''
    start, cue, reveal, end = beats(scene)
    zoom = _ZOOM[a['shot']]
    scale = .57 * zoom
    # Same camera origin as the art: global (540,1020). Feet remain on y=1020.
    ground = -920
    def pose(cx, y=ground, size=scale, tilt=0, opacity=1):
        return f'x: {cx - 240:.3f}, y: {y:.3f}, scaleX: {size:.4f}, scaleY: {size:.4f}, rotation: {tilt}, opacity: {opacity}, transformOrigin: "50% 100%"'
    action = a['action']
    quiet = a['emotion']=='serious' or scene.get('tone') in ('ciddi','uzgun','sakin','fisilti')
    recoil = 12 if quiet else 54
    home = 330 if action != 'react' else 495
    # Contact poses were measured in the rig's source coordinates. At -72
    # degrees its right paw lands at y~826; at rest, y~904.
    # The zoom uses the same stage camera origin, so paws stay on the object.
    contact_x, contact_arm = {
        'rocket': (622, -72), 'wall': (584, 0), 'lamp': (604, -72),
        'phone': (585, -87), 'file': (500, -72), 'box': (502, -72),
        'balloon': (640, 0), 'none': (500, -60),
        'battery': (584,-72), 'magnet': (580,-72), 'gear': (570,-72),
        'scale': (584,-72), 'globe': (560,-72),
    }[a['prop']]
    near = 540 + (contact_x - 540) * zoom
    if scene.get('_stage_continuity',{}).get('same_object'):
        home=near-15
    # Deliberate cut to a full pose avoids inheriting a prior rocket disappearance.
    lines = [_js('set', '#komur', pose(home), start), reset_animation(scene)]
    # Eyes lead the body. Contact arrives exactly at the spoken action cue.
    look = start + max(0, cue - start) * .2
    lines.append(_to('#pupils', 'x: 10, y: 3', look, cue, .16))
    approach = start + (cue - start) * .12
    if action != 'react':
        lines.append(_to('#komur', pose(near, tilt=-2), approach, cue, min(.65, (cue - approach) * .95), 'power2.inOut'))
        # One step, followed by planted feet; this is not an idle loop.
        for ident, origin, angle in (('leg-left', '155 510', -9), ('leg-right', '245 510', 7)):
            lines.append(_to('#' + ident, f'rotation: {angle}, svgOrigin: "{origin}"', approach, cue, .16))
            lines.append(_to('#' + ident, f'rotation: 0, svgOrigin: "{origin}"', start + (cue - start) * .65, cue, .16))
    angles = {'enter': (8, -74), 'inspect': (12, -28), 'point': (0, -87),
              'try': (7, -72), 'react': (32, -38), 'resolve': (-8, -65)}[action]
    if action in ('enter', 'point', 'try', 'resolve'):
        angles = (angles[0], contact_arm)
    for (ident, origin), angle in zip(_JOINTS[:2], angles):
        lines.append(_to('#' + ident, f'rotation: {angle}, svgOrigin: "{origin}"', cue, reveal, .24))
    if action == 'inspect':
        lines.append(_to('#komur', pose(near + (5 if quiet else 14), ground, scale, -2 if quiet else -5), cue, reveal, .32))
    if action == 'react':
        lines.append(_to('#komur', pose(home - recoil, ground, scale, -2 if quiet else -6), cue, reveal, .24))
    if action == 'enter' and a['prop'] == 'rocket':
        # Shrink to the hatch, then replace the body with the pilot in the window.
        entry = cue + (reveal - cue) * .25
        lines.append(_to('#komur', pose(740 + 200 * (zoom - 1), -930 - 238 * zoom, .21 * zoom, 0), entry, reveal, .48, 'power2.inOut'))
        lines.append(_to('#komur', 'opacity: 0', reveal, end, .15))
    elif action == 'enter' and a['prop'] in ('wall', 'none'):
        lines.append(_to('#komur', pose(730, ground - 8, scale * .72, 0), reveal, end, .55, 'power2.inOut'))
    else:
        # Withdrawal and reaction have a hold after them. Keep point gestures held.
        if action != 'point':
            lines.append(_to('#arm-right', 'rotation: -18, svgOrigin: "295 360"', reveal, end, .27))
        lines.append(_to('#komur', pose((home - recoil if action == 'react' else near - 15), tilt=_EMOTION[a['emotion']]['tilt']), reveal, end, .32))
    lines.append(blocking.posture_animation(scene,mode=action,mood=a['emotion'],cue=cue,reveal=reveal))
    lines.append(blocking.expression_animation(scene,mode=action,mood=a['emotion'],cue=cue,reveal=reveal))
    mood = _EMOTION[a['emotion']]
    lines.append(_to('#ears', f'rotation: {mood["ears"]}, svgOrigin: "200 170"', reveal, end, .19))
    lines.append(_to('#pupils', f'x: {mood["pupils"]}, y: {-3 if a["emotion"] == "thinking" else 0}', reveal, end, .18))
    lines.append(_to('#eyes', f'scaleX: {mood["eye"]}, scaleY: {mood["eye"]}, svgOrigin: "200 215"', reveal, end, .2))
    lines.append(_to('#komur .lid', f'scaleY: {mood["lid"]}, transformOrigin: "50% 0%"', reveal, end, .18))
    lines.append(_to('#mouth', f'scaleX: {mood["mouth"]}, transformOrigin: "50% 50%"', reveal, end, .18))
    return '\n'.join(lines)


CSS = '''
      #root.story-film .scene.with-stage { background:var(--stage-sky); }
      #root.story-film .scene.with-stage::before { content:""; position:absolute; left:0; right:0; top:1020px; bottom:0; background:var(--stage-floor); }
      #root.story-film .scene.with-stage .col { position:absolute; inset:0; display:block; padding:0; }
      #root.story-film .scene.with-stage .card { display:none; }
      #root.story-film .scene.with-stage .head { top:250px; left:120px; right:200px; width:auto; margin:0 !important; }
      #root.story-film .scene.with-stage .head .l1 { font-size:40px !important; letter-spacing:3px; }
      #root.story-film .scene.with-stage .head .l2 { font-size:64px !important; line-height:1.1; }
      #root.story-film .scene.with-stage .head span { color:var(--stage-ink); background:none; text-shadow:none; }
      .story-stage { position:absolute; left:90px; top:500px; width:900px; height:560px; pointer-events:none; }
      .story-stage .stage-art { display:block; width:900px; height:560px; overflow:visible; }
      .story-stage .stage-consequence,.story-stage .stage-pilot { opacity:0; }
      .story-stage .stage-caption { position:absolute; top:562px; left:15px; right:15px; margin:0; font:700 28px/1.18 var(--font-body); text-align:center; color:#25383d; opacity:0; }
      #root.story-film .scene.with-stage .sub, #root.story-film .scene.with-stage .sub.high { top:1160px; left:110px; right:110px; }
      #root.story-film .scene.with-stage .sub span { font-size:42px; line-height:1.2; }
      #root.story-film .sub.stage-sub span { background:#17212bea; color:#fff4de; }
'''
CSS += '\n'.join(f'#root.story-film .stage-theme-{name} {{ --stage-sky:{sky}; --stage-floor:{floor}; --stage-ink:{"#fff4de" if name == "space" else "#25383d"}; }}'
                 for name, (sky, floor) in _PALETTES.items())
