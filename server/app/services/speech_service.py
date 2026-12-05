"""Free online Edge speech; requests send only narration text to Microsoft."""
import asyncio
import threading

VOICES = {
    'en-KE-AsiliaNeural': 'Kenyan English · Asilia (female)',
    'en-KE-ChilembaNeural': 'Kenyan English · Chilemba (male)',
    'sw-KE-ZuriNeural': 'Kiswahili · Zuri (female)',
    'sw-KE-RafikiNeural': 'Kiswahili · Rafiki (male)',
}
_slots = threading.BoundedSemaphore(2)


class SpeechUnavailable(Exception):
    pass


async def _generate(text, voice, rate, pitch):
    import edge_tts
    audio = bytearray()
    request = edge_tts.Communicate(text, voice, rate=f'{rate:+d}%', pitch=f'{pitch:+d}Hz',
                                   connect_timeout=10, receive_timeout=30)
    async for chunk in request.stream():
        if chunk['type'] == 'audio':
            audio.extend(chunk['data'])
            if len(audio) > 5 * 1024 * 1024:
                raise SpeechUnavailable('Audio response was too large.')
    if not audio:
        raise SpeechUnavailable('No audio returned. Please try again.')
    return bytes(audio)


def synthesize(text, voice, rate=0, pitch=0):
    if not _slots.acquire(blocking=False):
        raise SpeechUnavailable('The voice service is busy. Please try again shortly.')
    try:
        return asyncio.run(asyncio.wait_for(_generate(text, voice, rate, pitch), timeout=60))
    except SpeechUnavailable:
        raise
    except Exception as error:
        raise SpeechUnavailable('The online voice service is unavailable. Try again or choose a browser voice.') from error
    finally:
        _slots.release()
