/* Adapted from server/voice/script.js: bounded speech chunks and stale-event guards. */
'use strict';
(() => {
  const synth = window.speechSynthesis;
  const supported = !!(synth && window.SpeechSynthesisUtterance);
  const $ = id => document.getElementById(id);
  let voices = [], chunks = [], cursor = 0, generation = 0;
  let active = null, owner = null, mode = 'idle', timer = null;
  let settings = {voice: 'edge:en-KE-AsiliaNeural', rate: 1, pitch: 1, volume: 1};
  try { settings = {...settings, ...JSON.parse(localStorage.getItem('maisha-speech') || '{}')}; } catch (_) {}
  for (const [key, min, max] of [['rate', .5, 2], ['pitch', 0, 2], ['volume', 0, 1]]) {
    const value = Number(settings[key]); settings[key] = Number.isFinite(value) ? Math.max(min, Math.min(max, value)) : 1;
  }
  const onlineVoices = [
    ['edge:en-KE-AsiliaNeural', 'Kenyan English · Asilia (female) · Online'],
    ['edge:en-KE-ChilembaNeural', 'Kenyan English · Chilemba (male) · Online'],
    ['edge:sw-KE-ZuriNeural', 'Kiswahili · Zuri (female) · Online'],
    ['edge:sw-KE-RafikiNeural', 'Kiswahili · Rafiki (male) · Online'],
  ];
  let audio = null, audioUrl = null, controller = null, engine = 'browser', playbackVoice = settings.voice;
  const csrf = JSON.parse($('initial-state').textContent).csrf_token;
  function releaseAudio() {
    if (audio) { audio.onended = null; audio.onerror = null; audio.pause(); audio.removeAttribute('src'); audio.load(); audio = null; }
    if (audioUrl) { URL.revokeObjectURL(audioUrl); audioUrl = null; }
  }
  function saveSettings() { try { localStorage.setItem('maisha-speech', JSON.stringify(settings)); } catch (_) {} }
  function icon() {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    for (const [key, value] of Object.entries({viewBox: '0 0 24 24', width: '18', height: '18', fill: 'none', stroke: 'currentColor', 'stroke-width': '1.7', 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true'})) svg.setAttribute(key, value);
    const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    path.setAttribute('d', 'M11 5 6 9H3v6h3l5 4V5Zm4 3a6 6 0 0 1 0 8m3-11a10 10 0 0 1 0 14');
    svg.append(path); return svg;
  }
  function splitText(value, limit = settings.voice.startsWith('edge:') ? 1800 : 180) {
    // Read prose naturally, leaving code blocks and Markdown syntax out of narration.
    let remaining = value.replace(/```[\s\S]*?(?:```|$)/g, ' Code block omitted. ')
      .replace(/^ {0,3}(?:(?:- *){2,}|(?:\* *){3,}|(?:_ *){3,})\r?$/gm, '\n')
      .replace(/!\[([^\]]*)\]\([^)]*\)/g, '$1').replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
      .replace(/-{2,}|[\u2013\u2014]/g, ', ')
      .replace(/^\s{0,3}(?:#{1,6}\s+|>\s*|[-*+]\s+)/gm, '').replace(/[*`_]/g, '').trim();
    const result = [];
    while (remaining.length) {
      let cut = Math.min(limit, remaining.length);
      if (cut < remaining.length) {
        const part = remaining.slice(0, cut);
        const sentence = Math.max(part.lastIndexOf('. '), part.lastIndexOf('! '), part.lastIndexOf('? '), part.lastIndexOf('\n'));
        const space = part.lastIndexOf(' ');
        if (sentence > 60) cut = sentence + 1; else if (space > 0) cut = space;
      }
      const chunk = remaining.slice(0, cut).trim(); if (chunk) result.push(chunk);
      remaining = remaining.slice(cut).trim();
    }
    return result;
  }
  function update(message) {
    $('speech-player').hidden = mode === 'idle';
    $('speech-status').textContent = message;
    $('speech-pause').textContent = mode === 'paused' ? 'Resume' : 'Pause';
    $('speech-pause').setAttribute('aria-label', mode === 'paused' ? 'Resume reading' : 'Pause reading');
    $('speech-progress').max = Math.max(chunks.length, 1); $('speech-progress').value = cursor;
    if (owner) {
      const label = mode === 'idle' ? 'Read aloud' : 'Stop reading';
      owner.title = label; owner.setAttribute('aria-label', label); owner.setAttribute('aria-pressed', String(mode !== 'idle'));
    }
  }
  function stop(message = 'Reading stopped') {
    generation++; clearTimeout(timer); timer = null; active = null; mode = 'idle';
    if (supported) synth.cancel();
    if (controller) { controller.abort(); controller = null; }
    releaseAudio();
    update(message); owner = null;
  }
  async function playOnline() {
    const token = generation;
    engine = 'online'; mode = 'playing'; update(`Preparing audio ${cursor + 1} of ${chunks.length}…`);
    const pending = new AbortController(); controller = pending;
    try {
      const response = await fetch('/api/speech', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf},
        body: JSON.stringify({text: chunks[cursor], voice: playbackVoice.slice(5), rate: Math.round((settings.rate - 1) * 100), pitch: Math.round((settings.pitch - 1) * 25)}), signal: pending.signal});
      if (!response.ok) { const data = await response.json().catch(() => ({})); throw new Error(data.error || 'Could not generate speech. Please try again.'); }
      const blob = await response.blob();
      if (token !== generation) return;
      controller = null; releaseAudio(); audioUrl = URL.createObjectURL(blob); audio = new Audio(audioUrl); audio.volume = settings.volume;
      audio.onended = () => {
        if (token !== generation) return;
        releaseAudio(); cursor++;
        if (mode === 'paused') return;
        playChunk();
      };
      audio.onerror = () => { if (token === generation) { stop(); $('speech-notice').textContent = 'Could not play this audio. Please try again.'; } };
      if (mode !== 'paused') { await audio.play(); if (token === generation) update(`Reading section ${cursor + 1} of ${chunks.length}`); }
    } catch (error) {
      if (token !== generation || error.name === 'AbortError') return;
      stop(); $('speech-notice').textContent = error.message || 'The online voice is unavailable. Try a browser voice.';
    }
  }
  function playChunk() {
    if (cursor >= chunks.length) { stop('Reading complete'); return; }
    if (playbackVoice.startsWith('edge:')) { playOnline(); return; }
    engine = 'browser';
    if (!supported) { stop(); $('speech-notice').textContent = 'Choose an online voice in Voice settings.'; return; }
    const token = generation;
    const utterance = new window.SpeechSynthesisUtterance(chunks[cursor]); active = utterance;
    const selected = playbackVoice === 'auto' ? preferredVoice() : voices.find(voice => voice.voiceURI === playbackVoice);
    if (selected) { utterance.voice = selected; utterance.lang = selected.lang; }
    utterance.rate = settings.rate; utterance.pitch = settings.pitch; utterance.volume = settings.volume;
    utterance.onstart = () => { if (token === generation && active === utterance && mode !== 'paused') update(`Reading section ${cursor + 1} of ${chunks.length}`); };
    utterance.onend = () => {
      if (token !== generation || active !== utterance) return;
      active = null; cursor++; update(`Read ${cursor} of ${chunks.length} sections`);
      if (mode === 'paused') return;
      timer = setTimeout(() => { if (token === generation && mode === 'playing') playChunk(); }, 60);
    };
    utterance.onerror = event => {
      if (token !== generation || active !== utterance) return;
      stop('Reading unavailable');
      $('speech-notice').textContent = event.error === 'not-allowed' ? 'Your browser blocked speech. Try Read aloud again.' : 'Speech is unavailable. Try another voice in Voice settings.';
    };
    mode = 'playing'; update(`Reading section ${cursor + 1} of ${chunks.length}`);
    try { synth.speak(utterance); } catch (_) { stop('Reading unavailable'); $('speech-notice').textContent = 'Could not start speech in this browser.'; }
  }
  function createButton(text, voiceOverride = null) {
    const button = document.createElement('button'); button.type = 'button'; button.className = 'copy speech-button'; button.append(icon());
    button.setAttribute('aria-label', 'Read aloud');
    button.title = button.getAttribute('aria-label'); button.disabled = !text.trim(); button.setAttribute('aria-pressed', 'false');
    button.addEventListener('click', () => {
      if (owner === button && mode !== 'idle') { stop(); return; }
      stop(); playbackVoice = voiceOverride || settings.voice; chunks = splitText(text, playbackVoice.startsWith('edge:') ? 1800 : 180); cursor = 0; owner = button; $('speech-notice').textContent = '';
      if (!chunks.length) { stop(); return; }
      if (supported) synth.resume(); playChunk();
    });
    return button;
  }
  let exportJob = null;
  function cancelDownload() {
    if (exportJob) { exportJob.controller.abort(); exportJob = null; }
  }
  function createDownloadButton(text, voiceOverride = null) {
    const button = document.createElement('button'); button.type = 'button'; button.className = 'copy mp3-button';
    function ready() { button.textContent = 'MP3'; button.title = 'Download response as MP3'; button.setAttribute('aria-label', button.title); }
    ready(); button.disabled = !text.trim();
    button.addEventListener('click', async () => {
      if (exportJob?.button === button) { cancelDownload(); return; }
      if (exportJob) { $('speech-notice').textContent = 'Another MP3 is being prepared. Finish or cancel it first.'; return; }
      if (!(voiceOverride || settings.voice).startsWith('edge:')) { $('speech-notice').textContent = 'Choose a Kenyan English or Kiswahili online voice in Voice settings to download an MP3.'; $('speech-dialog').showModal(); return; }
      if (text.length > 30000) { $('speech-notice').textContent = 'This reply is too long to export at once. Ask for a shorter version under 30,000 characters.'; return; }
      const pieces = splitText(text, 1800), selected = {...settings, voice: voiceOverride || settings.voice};
      if (!pieces.length) return;
      const job = {button, controller: new AbortController()}; exportJob = job;
      $('speech-notice').textContent = '';
      try {
        const parts = [];
        for (const [index, piece] of pieces.entries()) {
          button.textContent = `Cancel MP3 · ${index + 1}/${pieces.length}`;
          button.setAttribute('aria-label', 'Cancel MP3 generation'); button.title = 'Cancel MP3 generation';
          const response = await fetch('/api/speech', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf},
            body: JSON.stringify({text: piece, voice: selected.voice.slice(5), rate: Math.round((selected.rate - 1) * 100), pitch: Math.round((selected.pitch - 1) * 25)}), signal: job.controller.signal});
          if (!response.ok) { const data = await response.json().catch(() => ({})); throw new Error(data.error || 'Could not generate the MP3. Please try again.'); }
          parts.push(await response.blob());
        }
        if (job.controller.signal.aborted) return;
        const blob = new Blob(parts, {type: 'audio/mpeg'});
        const url = URL.createObjectURL(blob), link = document.createElement('a');
        link.href = url; link.download = `maisha-${selected.voice.slice(5)}-${new Date().toISOString().replace(/[:.]/g, '-')}.mp3`;
        link.click(); setTimeout(() => URL.revokeObjectURL(url), 60000);
        $('speech-notice').textContent = 'MP3 ready. Your download has been requested.';
      } catch (error) {
        $('speech-notice').textContent = error.name === 'AbortError' ? 'MP3 generation cancelled.' : (error.message || 'MP3 generation failed. Please try again.');
      } finally { if (exportJob === job) exportJob = null; ready(); }
    });
    return button;
  }
  function preferredVoice() {
    for (const language of ['en-ke', 'en-gb', 'en-us']) {
      const matches = voices.filter(voice => voice.lang.toLowerCase().replace('_', '-') === language);
      if (matches.length) return matches.find(voice => voice.localService) || matches[0];
    }
    return voices.find(voice => /^en(?:-|_)/i.test(voice.lang)) || voices.find(voice => voice.default) || voices[0];
  }
  function loadVoices() {
    voices = supported ? synth.getVoices() : [];
    const selected = preferredVoice();
    const select = $('speech-voice');
    select.replaceChildren(new Option(selected ? `Recommended · ${selected.name} (${selected.lang})` : 'Automatic · browser default', 'auto'), new Option('System default', ''));
    onlineVoices.slice().reverse().forEach(([value, label]) => { select.prepend(new Option(label, value)); });
    voices.forEach(voice => select.add(new Option(`${voice.name} (${voice.lang})${voice.localService ? ' · Device' : ''}`, voice.voiceURI)));
    select.value = onlineVoices.some(([value]) => value === settings.voice) || settings.voice === 'auto' || settings.voice === '' || voices.some(voice => voice.voiceURI === settings.voice) ? settings.voice : 'auto';
  }
  $('speech-pause').addEventListener('click', () => {
    if (engine === 'online') {
      if (mode === 'paused') {
        mode = 'playing';
        if (audio) audio.play().then(() => update('Reading aloud…')).catch(() => { stop(); $('speech-notice').textContent = 'Could not resume audio. Please try again.'; });
        else if (!controller) playChunk();
        else update('Preparing audio…');
      } else if (mode === 'playing') { mode = 'paused'; if (audio) audio.pause(); update('Reading paused'); }
      return;
    }
    if (mode === 'paused') { mode = 'playing'; if (active) { synth.resume(); update('Reading aloud…'); } else playChunk(); }
    else if (mode === 'playing') { clearTimeout(timer); mode = 'paused'; if (active) synth.pause(); update('Reading paused'); }
  });
  $('speech-stop').addEventListener('click', () => stop());
  $('speech-settings').addEventListener('click', () => $('speech-dialog').showModal());
  $('speech-settings-close').addEventListener('click', () => $('speech-dialog').close());
  $('speech-voice').addEventListener('change', () => { settings.voice = $('speech-voice').value; saveSettings(); });
  for (const key of ['rate', 'pitch', 'volume']) {
    const control = $('speech-' + key); control.value = settings[key];
    const label = () => { $('speech-' + key + '-value').textContent = key === 'volume' ? Math.round(settings[key] * 100) + '%' : Number(settings[key]).toFixed(1) + (key === 'rate' ? '×' : ''); };
    label(); control.addEventListener('input', () => { settings[key] = Number(control.value); label(); saveSettings(); });
  }
  loadVoices();
  if (supported) synth.addEventListener('voiceschanged', loadVoices);
  window.addEventListener('pagehide', () => { stop(); cancelDownload(); });
  window.MaishaSpeech = {createButton, createDownloadButton, cancelDownload, stop, swahiliVoice: () => settings.voice.startsWith('edge:sw-') ? settings.voice : 'edge:sw-KE-ZuriNeural'};
})();
