# Variantes armónicas musicales para "Datos que cuentan".
# Cada video recibe una variante distinta (tonalidad, modo, progresión, tempo, textura y timbre).
# El registro guarda qué variante usa cada video; un video nuevo toma la primera combinación no usada.
import json, os, itertools, numpy as np

SR = 48000
REG = os.environ.get('DC_VARIANTES', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'estado', 'variantes_musicales.json'))
NOTAS = ['Do', 'Do#', 'Re', 'Mib', 'Mi', 'Fa', 'Fa#', 'Sol', 'Lab', 'La', 'Sib', 'Si']
MODOS = {'mayor': [0, 2, 4, 5, 7, 9, 11], 'menor': [0, 2, 3, 5, 7, 8, 10], 'dorico': [0, 2, 3, 5, 7, 9, 10],
         'mixolidio': [0, 2, 4, 5, 7, 9, 10], 'lidio': [0, 2, 4, 6, 7, 9, 11]}
# Progresiones en grados (0 = tónica). 'V+' = dominante mayor en modo menor
PROGS = {'i-VI-III-VII': [0, 5, 2, 6], 'I-V-vi-IV': [0, 4, 5, 3], 'i-iv-i-V+': [0, 3, 0, 'V+'], 'i-iv-VII-III': [0, 3, 6, 2],
         'I-II-vi-V': [0, 1, 5, 4], 'i-VII-VI-V+': [0, 6, 5, 'V+'], 'I-iii-IV-I': [0, 2, 3, 0], 'I-vi-ii-V': [0, 5, 1, 4],
         'i-III-VII-iv': [0, 2, 6, 3], 'I-IV-vi-V': [0, 3, 5, 4], 'i-v-VI-IV': [0, 4, 5, 3], 'I-bVII-IV-I': [0, 6, 3, 0]}

# Variantes asignadas a los ocho videos (todas distintas entre sí). Estilo etéreo: pads lentos, notas suaves y reverberación
FIJAS = {
 '01-robo-pantalla':    dict(tonica=2,  modo='menor',     prog='i-VI-III-VII', bpm=76, textura='arpegio_lento',  timbre='seno'),
 '02-sabado':           dict(tonica=7,  modo='mayor',     prog='I-V-vi-IV',    bpm=84, textura='pendulo_lento',  timbre='cristal'),
 '03-homicidios':       dict(tonica=9,  modo='dorico',    prog='i-iv-i-V+',    bpm=66, textura='respiracion',    timbre='seno'),
 '04-informaticos':     dict(tonica=4,  modo='menor',     prog='i-iv-VII-III', bpm=80, textura='eco',            timbre='cristal'),
 '05-calle-celular':    dict(tonica=5,  modo='lidio',     prog='I-II-vi-V',    bpm=78, textura='gotas',          timbre='vidrio'),
 '06-detenidos':        dict(tonica=0,  modo='menor',     prog='i-VII-VI-V+',  bpm=72, textura='notas_largas',   timbre='seno'),
 '07-violencia-sexual': dict(tonica=10, modo='mayor',     prog='I-iii-IV-I',   bpm=60, textura='brillo',         timbre='seno'),
 '08-lluvia':           dict(tonica=3,  modo='mixolidio', prog='I-vi-ii-V',    bpm=70, textura='campana_suave',  timbre='vidrio'),
}
TEXTURAS = ['arpegio_lento', 'pendulo_lento', 'respiracion', 'eco', 'gotas', 'notas_largas', 'brillo', 'campana_suave']

def firma(v): return (v['tonica'], v['modo'], v['prog'], v['textura'])

def asignar(video_id):
    reg = json.load(open(REG)) if os.path.exists(REG) else {}
    if video_id in reg: return reg[video_id]
    if video_id in FIJAS: v = dict(FIJAS[video_id])
    else:
        usadas = {tuple(firma(x)) for x in reg.values()} | {(x['tonica'], x['prog']) for x in reg.values()}
        for t, m, p, tx in itertools.product(range(12), MODOS, PROGS, TEXTURAS):
            if (t, m, p, tx) in usadas or (t, p) in usadas: continue
            if (('i' in p.split('-')[0]) != (m in ('menor', 'dorico'))): continue
            v = dict(tonica=t, modo=m, prog=p, bpm=58 + (len(reg) * 5) % 30, textura=tx, timbre=['seno', 'cristal', 'vidrio'][len(reg) % 3]); break
    v['nombre'] = f"{NOTAS[v['tonica']]} {v['modo']} · {v['prog']} · {v['bpm']} BPM · {v['textura'].replace('_', ' ')} · {v['timbre']}"
    reg[video_id] = v; json.dump(reg, open(REG, 'w'), ensure_ascii=False, indent=1)
    return v

def hz(midi): return 440.0 * 2 ** ((midi - 69) / 12)

def acordes(v):
    esc = MODOS[v['modo']]; base = 60 + v['tonica'] - (12 if v['tonica'] > 7 else 0)   # tónica en la octava 4 (sin graves sostenidos)
    out = []
    for g in PROGS[v['prog']]:
        if g == 'V+': raiz = base + 7; out.append([raiz, raiz + 4, raiz + 7]); continue
        out.append([base + esc[(g + k) % 7] + 12 * ((g + k) // 7) for k in (0, 2, 4)])
    return out

def env(n, a, d, s=0.0):
    t = np.arange(n) / SR; return np.minimum(1, t / max(a, 1e-4)) * (s + (1 - s) * np.exp(-t / d))

def nota(f, dur, timbre, vel=1.0):
    """Notas suaves: ataque lento y caída larga, sin percusión."""
    n = int(dur * SR); t = np.arange(n) / SR
    if timbre == 'cristal': x = np.sin(2 * np.pi * f * t) + 0.10 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / 0.8)
    elif timbre == 'vidrio': x = np.sin(2 * np.pi * f * t) + 0.06 * np.sin(2 * np.pi * 3 * f * t) * np.exp(-t / 0.5)
    else: x = np.sin(2 * np.pi * f * t) + 0.12 * np.sin(2 * np.pi * 2 * f * t)
    x *= np.minimum(1, t / 0.06) * np.exp(-t / max(dur * 0.45, 0.4))
    fade = np.minimum(1, (n - np.arange(n)) / (0.05 * SR)); return x * fade * vel

def campana_firma(tonica_midi):
    """La campana de cierre de las primeras réplicas (senos puros, registro medio) en la tonalidad del video."""
    raiz = tonica_midi
    while hz(raiz) < 440: raiz += 12
    while hz(raiz) >= 620: raiz -= 12
    tri = [raiz, raiz + (3 if False else 4), raiz + 7]
    return tri

def reverb(x, seg=2.6, mezcla=0.3):
    rng = np.random.default_rng(11); n = int(seg * SR); t = np.arange(n) / SR
    ir = rng.normal(0, 1, n) * np.exp(-t / (seg / 5)); ir = np.convolve(ir, np.ones(24) / 24, 'same'); ir /= np.sqrt(np.sum(ir ** 2))
    m = len(x) + n; N = 1 << (m - 1).bit_length()
    y = np.fft.irfft(np.fft.rfft(x, N) * np.fft.rfft(ir, N), N)[:len(x)]
    return (1 - mezcla) * x + mezcla * y / max(np.max(np.abs(y)), 1e-9) * np.max(np.abs(x))

def componer(video_id, total, inicio, firma_t, sonido='pad'):
    """Música etérea: pads lentos (como la réplica de detenidos), capa de brillo, notas suaves según la textura,
    reverberación y cierre con la campana grave de las primeras réplicas en la tonalidad del video."""
    v = asignar(video_id); ch = acordes(v); beat = 60 / v['bpm']; bar = beat * 4
    n = int(total * SR); mix = np.zeros(n)
    def add(x, t, g=1.0):
        i = int(t * SR); j = min(n, i + len(x))
        if i < n: mix[i:j] += g * x[:j - i]
    def pad(notas, t, dur, g, sw=1.4):
        m = int(dur * SR); tt = np.arange(m) / SR
        x = sum(np.sin(2 * np.pi * hz(p) * tt) + np.sin(2 * np.pi * hz(p) * 1.0012 * tt) + 0.12 * np.sin(2 * np.pi * 2 * hz(p) * tt) for p in notas) / 2
        x *= np.minimum(1, tt / sw) * np.minimum(1, (dur - tt) / sw); add(x, t, g)
    tex = v['textura']; tim = v['timbre']
    gpad = {'pad': 0.05, 'pulso': 0.035, 'piano': 0.03}.get(sonido, 0.05)
    if sonido == 'piano': tex = 'piano'
    pad(ch[0], 0.0, inicio + 1.0, gpad)
    t = inicio; k = 0; seg = bar * 2          # cada acorde dura dos compases: cambios lentos
    while t < firma_t - 0.05:
        c = ch[k % len(ch)]; dur = min(seg, firma_t - t)
        pad(c, t, dur + 1.2, gpad)
        steps = []; nb = int(round(seg / beat))
        if sonido == 'pulso':  # pulso suave: un toque tonal corto en cada pulso, sin percusión ni ruido
            for i in range(nb):
                if t + i * beat >= firma_t - 0.2: break
                m = int(0.18 * SR); tt = np.arange(m) / SR
                f = hz(c[0] + (12 if i % 2 else 0)); x = np.sin(2 * np.pi * f * tt) * np.minimum(1, tt / 0.003) * np.exp(-tt / 0.05)
                add(x, t + i * beat, 0.045 if i % 4 == 0 else 0.028)
        if tex == 'arpegio_lento': steps = [(i * beat, c[i % 3]) for i in range(nb)]
        elif tex == 'pendulo_lento': seq = [0, 1, 2, 1]; steps = [(i * beat, c[seq[i % 4]]) for i in range(nb)]
        elif tex == 'notas_largas': steps = [(0, c[2]), (bar, c[1])]
        elif tex == 'eco': steps = [(o, c[1]) for o in (0, beat * 0.75, beat * 1.5)] + [(bar, c[2]), (bar + beat * 0.75, c[2])]
        elif tex == 'gotas': steps = [(o * beat, c[j % 3] + 12) for j, o in enumerate([0.5, 3.5, 6.75])]
        elif tex == 'campana_suave': steps = [(0, c[0] + 12), (bar, c[2])]
        elif tex == 'respiracion': steps = [(beat * 2, c[2])]
        elif tex == 'brillo': steps = []
        elif tex == 'piano': steps = [(0, c[0] + 12), (beat * 2, c[2] + 12), (bar + beat, c[1] + 12)]
        for j, (o, p) in enumerate(steps):
            if t + o >= firma_t - 0.2: continue
            g = 0.06 if tex != 'eco' else 0.06 * (0.55 ** (j % 3 if j < 3 else j - 3))
            if tex == 'piano':  # nota de piano: ataque rápido, armónicos y caída natural
                m = int(beat * 3 * SR); tt = np.arange(m) / SR; f = hz(p)
                x = (np.sin(2*np.pi*f*tt) + 0.45*np.sin(2*np.pi*2*f*tt) + 0.2*np.sin(2*np.pi*3*f*tt)) * np.minimum(1, tt/0.004) * np.exp(-tt/0.7)
                add(x, t + o, 0.05); continue
            add(nota(hz(p), beat * (3.0 if tex in ('notas_largas', 'campana_suave', 'respiracion') else 2.2), tim, g), t + o)
        t += seg; k += 1
    tonica = ch[0]; quedan = total - firma_t
    pad(tonica, firma_t, quedan, gpad, sw=0.8)
    tri = campana_firma(tonica[0]) if v['modo'] in ('mayor', 'mixolidio', 'lidio') else [r for r in campana_firma(tonica[0])]
    if v['modo'] in ('menor', 'dorico'): tri[1] -= 1
    m = int(min(2.6, quedan) * SR); tt = np.arange(m) / SR; e = np.minimum(1, tt / 0.004) * np.exp(-tt / 0.9)
    bell = sum(np.sin(2 * np.pi * hz(q) * tt) * a for q, a in zip(tri, (1, 0.6, 0.5))) * e * 0.5
    mix = reverb(mix, 2.8, 0.35)
    from scipy.signal import butter, sosfiltfilt
    mix = sosfiltfilt(butter(4, [160, 1500], 'bandpass', fs=SR, output='sos'), mix)   # ni graves ni agudos: entre 160 y 1.500 Hz   # sin zumbido: fuera todo lo que está por debajo de 160 Hz
    add(bell, firma_t, 0.9 * 0.12)
    fin = np.ones(n); m = int(1.5 * SR); fin[-m:] = np.linspace(1, 0, m); mix *= fin
    return mix, v
