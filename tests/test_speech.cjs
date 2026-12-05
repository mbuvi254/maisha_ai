// Speech lifecycle tests with a simulated browser speech engine; no network/audio needed.
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
class Node {
  constructor() { this.listeners = {}; this.children = []; this.value = ''; this.attributes = {}; }
  setAttribute(key, value) { this.attributes[key] = value; }
  getAttribute(key) { return this.attributes[key]; }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  prepend(node) { this.children.unshift(node); }
  add(node) { this.children.push(node); }
  addEventListener(event, fn) { this.listeners[event] = fn; }
  click() { return this.listeners.click?.(); }
}
function setup(supported = true, voice = 'auto', request) {
  const nodes = new Map(), utterances = [], timers = [], downloads = [];
  const synth = {cancel() {}, resume() {}, pause() {}, getVoices() { return []; }, addEventListener() {}, speak(u) { utterances.push(u); }};
  const audios = [];
  class Audio { constructor(url) { this.url = url; audios.push(this); } play() { this.played = true; return Promise.resolve(); } pause() { this.paused = true; } removeAttribute() {} load() {} }
  const window = {speechSynthesis: supported ? synth : undefined, SpeechSynthesisUtterance: function(text) { this.text = text; }, addEventListener() {}};
  const document = {getElementById(id) { if (!nodes.has(id)) { nodes.set(id, new Node()); if (id === 'initial-state') nodes.get(id).textContent = '{"csrf_token":"test"}'; } return nodes.get(id); }, createElement(tag) { const node = new Node(); if (tag === 'a') node.click = () => downloads.push(node); return node; }, createElementNS() { return new Node(); }};
  vm.runInNewContext(fs.readFileSync('server/app/static/speech.js', 'utf8'), {window, document, localStorage: {getItem() { return JSON.stringify({voice}); }, setItem() {}}, fetch: request, AbortController, Audio, Blob, URL: {createObjectURL() { return 'blob:test'; }, revokeObjectURL() {}}, Option: function(label, value) { this.label = label; this.value = value; }, setTimeout(fn) { timers.push(fn); return timers.length; }, clearTimeout() {}});
  return {speech: window.MaishaSpeech, nodes, utterances, timers, audios, downloads};
}
const env = setup();
const button = env.speech.createButton('Hello. ' + 'A long response with useful words. '.repeat(25));
button.click();
assert.equal(button.attributes['aria-pressed'], 'true');
assert.ok(env.utterances[0].text.length <= 180);
const first = env.utterances[0];
env.nodes.get('speech-pause').click();
assert.equal(env.nodes.get('speech-pause').textContent, 'Resume');
first.onend();
assert.equal(env.utterances.length, 1);
env.nodes.get('speech-pause').click();
assert.equal(env.utterances.length, 2);
env.speech.stop();
assert.equal(button.attributes['aria-pressed'], 'false');
const previous = env.utterances.length;
env.utterances.at(-1).onend(); env.timers.forEach(fn => fn());
assert.equal(env.utterances.length, previous, 'stale events must not restart speech');
assert.equal(env.nodes.get('speech-player').hidden, true);
const plain = env.speech.createButton('## Hello **friend**\n```js\nalert(1)\n```');
plain.click();
assert.equal(env.utterances.at(-1).text.includes('alert(1)'), false);
assert.equal(env.utterances.at(-1).text.includes('**'), false);
const separators = env.speech.createButton('Hello\n---\n- - -\n***\n___\nWorld -- a follow-up costs -5 and is well-known.');
separators.click();
const spoken = env.utterances.at(-1).text;
assert.equal(spoken.includes('--'), false);
assert.equal(spoken.includes('- - -'), false);
assert.ok(spoken.includes('-5') && spoken.includes('well-known'));
const unavailable = setup(false).speech.createButton('Hello');
assert.equal(unavailable.disabled, false);
console.log('PASS: chunking, pause/resume, stop, stale events, Markdown cleanup, unsupported browsers');

(async () => {
  let requestOptions;
  const online = setup(false, 'edge:sw-KE-ZuriNeural', async (url, options) => {
    assert.equal(url, '/api/speech'); requestOptions = options;
    return {ok: true, blob: async () => ({})};
  });
  const button = online.speech.createButton('Habari yako?'); button.click();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(JSON.parse(requestOptions.body).voice, 'sw-KE-ZuriNeural');
  assert.equal(requestOptions.headers['X-CSRF-Token'], 'test');
  assert.equal(online.audios[0].played, true);
  online.nodes.get('speech-pause').click(); assert.equal(online.audios[0].paused, true);
  online.nodes.get('speech-pause').click();
  online.audios[0].onended();
  assert.equal(online.nodes.get('speech-player').hidden, true);
  let signal;
  const pending = setup(false, 'edge:en-KE-AsiliaNeural', (url, options) => {
    signal = options.signal; return new Promise(() => {});
  });
  pending.speech.createButton('Hello').click(); pending.speech.stop();
  assert.equal(signal.aborted, true);
  console.log('PASS: online playback without browser voices, CSRF, pause/resume, completion, request cancellation');
})().catch(error => { console.error(error); process.exitCode = 1; });

(async () => {
  const requests = [];
  const env = setup(false, 'edge:sw-KE-ZuriNeural', async (url, options) => {
    requests.push(JSON.parse(options.body)); return {ok: true, blob: async () => new Blob(['mp3-audio'])};
  });
  const button = env.speech.createDownloadButton('Habari. '.repeat(400));
  await button.click();
  assert.ok(requests.length > 1, 'long exports should use bounded requests');
  assert.ok(requests.every(request => request.text.length <= 1800 && request.voice === 'sw-KE-ZuriNeural'));
  assert.equal(env.downloads.length, 1);
  assert.ok(env.downloads[0].download.endsWith('.mp3'));
  assert.equal(button.textContent, 'MP3');
  const failed = setup(false, 'edge:en-KE-AsiliaNeural', async () => ({ok: false, json: async () => ({error: 'Service unavailable'})}));
  await failed.speech.createDownloadButton('Hello').click();
  assert.equal(failed.downloads.length, 0);
  assert.equal(failed.nodes.get('speech-notice').textContent, 'Service unavailable');
  console.log('PASS: MP3 export, long-response chunking, selected voice, filename, failure without partial downloads');
})().catch(error => { console.error(error); process.exitCode = 1; });
