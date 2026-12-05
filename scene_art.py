"""Bounded, declarative illustrations: no generated HTML, scripts or remote resources."""
import html
import json
import math
import re

COLOR = re.compile(r'#[0-9a-fA-F]{6}|none')
PATH = re.compile(r'[MmLlHhVvCcSsQqTtAaZz0-9eE.,+\s-]+')


def number(value, low, high):
    return type(value) in (int, float) and low <= value <= high and math.isfinite(value)


def validate_focus(focus):
    """A bounded framing instruction, never generated CSS or a pixel treatment."""
    if (not isinstance(focus,dict) or set(focus)!={'x','y','scale'} or
            not number(focus.get('x'),0,100) or not number(focus.get('y'),0,100) or
            not number(focus.get('scale'),1,1.35)):
        return ['Görsel odağı x/y (0–100) ve scale (1–1.35) içermeli.']
    return []


def validate(art, word_count=None):
    if not isinstance(art, dict) or set(art)-{'background', 'layers'}:
        return ['Canlandırma background ve layers içeren nesne olmalı.']
    errors=[]
    if not isinstance(art.get('background'), str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',art['background']):
        errors.append('Canlandırma arka planı altı haneli renk olmalı.')
    layers=art.get('layers')
    if not isinstance(layers,list) or not 1 <= len(layers) <= 12:
        return errors+['Canlandırma 1–12 nesne katmanı içermeli.']
    for layer in layers:
        if not isinstance(layer,dict) or set(layer)-{'name','paths','move','appear','origin','at_word'}:
            errors.append('Canlandırma katmanı geçersiz.');continue
        if not isinstance(layer.get('name'),str) or not 1 <= len(layer['name']) <= 100:
            errors.append('Nesnenin kısa bir adı olmalı.')
        paths=layer.get('paths')
        if not isinstance(paths,list) or not 1 <= len(paths) <= 16:
            errors.append('Her nesne 1–16 çizim yolu içermeli.');continue
        for path in paths:
            if not isinstance(path,dict) or set(path)-{'d','fill','stroke','width'}:
                errors.append('Çizim yolu geçersiz.');continue
            d=path.get('d')
            if not isinstance(d,str) or not 1 <= len(d) <= 4000 or not PATH.fullmatch(d) or not d.lstrip().startswith(('M','m')):
                errors.append('Çizim yolu yalnız SVG koordinatları içermeli.')
            elif any(not number(float(v),-10000,10000) for v in re.findall(r'[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?',d)):
                errors.append('Çizim koordinatları sınır dışında.')
            for key in ('fill','stroke'):
                if not isinstance(path.get(key,'none'),str) or not COLOR.fullmatch(path.get(key,'none')):
                    errors.append('Çizim rengi altı haneli renk veya none olmalı.')
            if not number(path.get('width',2),0,20):errors.append('Çizgi kalınlığı 0–20 olmalı.')
        move=layer.get('move',{})
        if not isinstance(move,dict) or set(move)-{'x','y','rotate','scale'}:
            errors.append('Nesne hareketi geçersiz.')
        else:
            for key,low,high in [('x',-940,940),('y',-600,600),('rotate',-360,360),('scale',.1,3)]:
                if key in move and not number(move[key],low,high):errors.append('Nesne hareketi sınır dışında.')
        if not number(layer.get('appear',0),0,.8):errors.append('Nesne giriş zamanı 0–0.8 olmalı.')
        anchor=layer.get('at_word')
        if 'at_word' in layer and (type(anchor) is not int or anchor<1 or
                (word_count is not None and anchor>word_count)):
            errors.append('Nesne at_word değeri konuşma içindeki pozitif kelime numarası olmalı.')
        origin=layer.get('origin',[470,300])
        if not isinstance(origin,list) or len(origin)!=2 or not number(origin[0],0,940) or not number(origin[1],0,600):
            errors.append('Dönüş merkezi çizim alanında iki koordinat olmalı.')
    if len(json.dumps(art))>100_000:errors.append('Canlandırma çok büyük.')
    return errors


def validate_plan(plan, word_count=None):
    if not isinstance(plan,dict) or set(plan)-{'mode','prompt','animation','focus','at_word','reveal_word','second_prompt','archive'}:
        return ['Görsel planı mode, prompt ve animation içermeli.']
    errors=[]
    if plan.get('mode') not in ('realistic','animation'):errors.append('Görsel planı realistic veya animation olmalı.')
    if not isinstance(plan.get('prompt'),str) or not 10 <= len(plan['prompt'].strip()) <= 1600:
        errors.append('Görsel planı 10–1600 karakterlik somut olay tarifi içermeli.')
    if 'second_prompt' in plan and (not isinstance(plan['second_prompt'],str) or not 10 <= len(plan['second_prompt'].strip()) <= 1600):
        errors.append('Görsel planı second_prompt 10–1600 karakterlik somut olay tarifi olmalı.')
    if 'archive' in plan and (not isinstance(plan['archive'],str) or len(plan['archive']) > 80 or not 2 <= len(plan['archive'].split()) <= 6):
        errors.append('Görsel planı archive 2–6 kelimelik İngilizce arama sorgusu olmalı.')
    if 'focus' in plan:errors+=validate_focus(plan['focus'])
    for name in ('at_word','reveal_word'):
        anchor=plan.get(name)
        if name in plan and (type(anchor) is not int or anchor<1 or
                (word_count is not None and anchor>word_count)):
            errors.append(f'Görsel planı {name} konuşma içindeki pozitif kelime numarası olmalı.')
    if (type(plan.get('at_word',1)) is int and type(plan.get('reveal_word')) is int and
            plan.get('at_word',1)>plan['reveal_word']):
        errors.append('Görsel planında cevap görselden önce açılamaz.')
    if 'animation' in plan or plan.get('mode') == 'animation':
        errors += validate(plan.get('animation'), word_count)
    return errors


def markup(art):
    errors=validate(art)
    if errors:raise ValueError(' '.join(errors))
    layers=[]
    for i,layer in enumerate(art['layers']):
        paths=''.join(f'<path d="{html.escape(p["d"],quote=True)}" fill="{p.get("fill","none")}" stroke="{p.get("stroke","none")}" stroke-width="{p.get("width",2)}" stroke-linecap="round" stroke-linejoin="round"/>' for p in layer['paths'])
        layers.append(f'<g class="art-layer-{i}">{paths}</g>')
    return '<svg class="support-media story-art" viewBox="0 0 940 600" aria-hidden="true">'+f'<path d="M0 0H940V600H0Z" fill="{art["background"]}"/>'+''.join(layers)+'</svg>'


def animation(art,selector,start,end,word_times=()):
    lines=[]
    for i,layer in enumerate(art['layers']):
        target=json.dumps(selector+f' .art-layer-{i}')
        anchor=layer.get('at_word')
        spoken=type(anchor) is int and 1<=anchor<=len(word_times)
        at=word_times[anchor-1][1] if spoken else start+(end-start)*layer.get('appear',0)
        at=max(start,min(at,end-.05))
        available=max(.01,end-at-.02)
        # A narrated action makes one clear move, then holds its readable result.
        # Old proportional plans retain their original continuous motion.
        duration=min(1.2,available*.7) if spoken else max(.01,end-at-.08)
        move=layer.get('move',{})
        initial={'x':0,'y':0,'rotation':0,'scale':1,'svgOrigin':' '.join(map(str,layer.get('origin',[470,300])))}
        final={('rotation' if k=='rotate' else k):v for k,v in move.items()}
        final.update(duration=round(duration,4),ease='power1.inOut',immediateRender=False)
        if move:lines.append(f'tl.fromTo({target},{json.dumps(initial)},{json.dumps(final)},{at:.4f});')
        if layer.get('appear',0) or spoken:
            lines.append(f'tl.set({target},{{opacity:0}},{start:.4f});')
            lines.append(f'tl.to({target},{{opacity:1,duration:{min(.18,available):.4f},immediateRender:false}},{at:.4f});')
    return '\n'.join(lines)
