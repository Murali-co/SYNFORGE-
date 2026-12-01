from pathlib import Path
from pipeline.schemas import Sample
from agents.verifier import VerifierAgent
from multimodal.image_engine import generate_procedural_images
from services.code_guard import definition_mismatch


def _sample(code, response):
    return Sample(instruction=f'What does OBD-II trouble code {code} mean?', response=response,
                  domain='automotive diagnostics',difficulty='easy')


def test_guard_blocks_obvious_wrong_definitions():
    assert definition_mismatch('What does P0138 mean?', 'Mass airflow sensor circuit low input.')[0]
    assert definition_mismatch('What does P0135 mean?', 'Mass airflow sensor circuit malfunction.')[0]
    assert definition_mismatch('What does P0100 indicate?', 'Fuel pressure is low in the engine.')[0]


def test_guard_keeps_correct_but_unverified():
    s = _sample('P0301', 'P0301 means a cylinder 1 misfire.')
    assert VerifierAgent([]).run(s).status == 'unverified'


def test_invalid_mismatch_cannot_pass_verifier():
    assert VerifierAgent([]).run(_sample('P0138', 'Mass airflow sensor low input.')).status == 'invalid'


def test_procedural_image_outputs_valid_png_and_labels(tmp_path):
    rows=generate_procedural_images(tmp_path, count=2)
    assert len(rows)==2
    assert (tmp_path/'metadata.jsonl').exists()
    for row in rows:
        from PIL import Image
        with Image.open(tmp_path/row['path']) as image:
            assert image.size == (512,320)
            assert image.format == 'PNG'
        assert row['label'] in row['caption']
        assert row['engine'] == 'Pillow procedural renderer'


def test_audio_file_and_metadata_with_fake_tts(tmp_path, monkeypatch):
    """Tests file/metadata logic without relying on installed Windows voices."""
    import sys
    import types
    import wave
    class Engine:
        def setProperty(self, *args): pass
        def save_to_file(self, text, target):
            with wave.open(str(target), 'wb') as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(16000)
                wav.writeframes(b'\x00\x00'*16000)
        def runAndWait(self): pass
        def stop(self): pass
    monkeypatch.setitem(sys.modules, 'pyttsx3', types.SimpleNamespace(init=lambda: Engine()))
    from multimodal.audio_engine import generate_audio
    rows = generate_audio(tmp_path, ['Hello synthetic audio test.'])
    assert rows[0]['duration_seconds'] == 1.0
    assert (tmp_path/'metadata.jsonl').exists()
    assert (tmp_path/rows[0]['path']).exists()
