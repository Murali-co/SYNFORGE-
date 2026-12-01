"""Local Windows TTS dataset creation. No cloud API or impersonation."""
from __future__ import annotations
import json
import csv
import wave
from pathlib import Path

SCRIPTS = [
    'Diagnostic code P0301 indicates a misfire detected in cylinder one.',
    'Code P0302 indicates a misfire detected in cylinder two.',
    'Code P0420 generally refers to catalyst system efficiency below threshold.',
    'Code P0171 indicates a lean fuel mixture on bank one.',
    'Code P0442 refers to a small evaporative emission system leak.',
]


def generate_audio(folder, scripts=None, rate=165):
    try:
        import pyttsx3
    except ImportError as exc:
        raise RuntimeError('Audio TTS dependency missing. Run: python -m pip install pyttsx3 pywin32') from exc
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    texts = scripts or SCRIPTS
    engine = pyttsx3.init()
    engine.setProperty('rate', rate)
    records=[]
    try:
        for i,text in enumerate(texts):
            name=f'speech_{i+1:04d}.wav'
            path=folder/name
            engine.save_to_file(text, str(path))
            engine.runAndWait()
            if not path.exists() or path.stat().st_size < 44:
                raise RuntimeError(f'Local TTS did not save {path}. Check Windows speech voices / pyttsx3 installation.')
            try:
                with wave.open(str(path),'rb') as wav:
                    duration=round(wav.getnframes()/wav.getframerate(),3)
                    sample_rate=wav.getframerate()
                    channels=wav.getnchannels()
            except wave.Error as exc:
                raise RuntimeError(f'TTS wrote an unreadable WAV file: {name}') from exc
            records.append({'id':f'audio_{i+1:04d}', 'modality':'audio','path':name,
                            'transcript':text,'duration_seconds':duration,'sample_rate':sample_rate,
                            'channels':channels,'engine':'Windows local TTS (pyttsx3)',
                            'verification':'audio_file_valid', 'transcript_verified':'not_independently_checked',
                            'synthetic':True})
    finally:
        engine.stop()
    with (folder/'metadata.jsonl').open('w',encoding='utf8') as f:
        for row in records: f.write(json.dumps(row,ensure_ascii=False)+'\n')
    with (folder/'metadata.csv').open('w',newline='',encoding='utf8') as f:
        writer=csv.DictWriter(f,fieldnames=list(records[0]) if records else ['id'])
        writer.writeheader()
        writer.writerows(records)
    return records
