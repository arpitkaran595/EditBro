# Banco Sam Villaz · transcribe un video palabra por palabra (con el segundo exacto de cada una).
# Uso: python transcribir.py "<video>"
# Sale: palabras.js (para los subtítulos), palabras.json y transcripcion.txt (el texto con sus segundos).
import json, sys
from pathlib import Path
from faster_whisper import WhisperModel

video = sys.argv[1]
modelo = WhisperModel('small', device='cpu', compute_type='int8')
partes, info = modelo.transcribe(video, language=None, word_timestamps=True, vad_filter=True)
palabras, lineas = [], []
for p in partes:
    lineas.append(f'[{p.start:6.2f} – {p.end:6.2f}] {p.text.strip()}')
    for w in p.words or []:
        t = w.word.strip()
        if t:
            palabras.append({'w': t, 's': round(w.start, 3), 'e': round(w.end, 3)})
Path('palabras.json').write_text(json.dumps(palabras, ensure_ascii=False, indent=1), encoding='utf-8')
Path('palabras.js').write_text('window.PALABRAS = ' + json.dumps(palabras, ensure_ascii=False) + ';\n', encoding='utf-8')
Path('transcripcion.txt').write_text('\n'.join(lineas) + '\n', encoding='utf-8')
print(f'Listo: {len(palabras)} palabras, idioma {info.language}. Archivos: palabras.js, palabras.json, transcripcion.txt')
