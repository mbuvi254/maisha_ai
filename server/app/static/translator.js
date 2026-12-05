'use strict';
(() => {
  const dialog = $('translator-dialog'), source = $('translator-source');
  let controller = null, revision = 0, slowTimer = null;
  function cancel() { clearTimeout(slowTimer); $('translator-cancel').hidden = true; revision++; if (controller) controller.abort(); controller = null; $('translator-submit').disabled = false; $('translator-submit').textContent = 'Translate to Kiswahili'; }
  function clearResult() { $('translator-result').hidden = true; $('translator-output').replaceChildren(); $('translator-tools').replaceChildren(); }
  function count() { $('translator-count').textContent = `${source.value.length.toLocaleString()} / 6,000`; }
  function open(text = '') {
    cancel(); clearResult(); $('translator-status').textContent = ''; source.value = text; count();
    if (!dialog.open) dialog.showModal(); source.focus();
    if (text.length > 6000) $('translator-status').textContent = 'This response is over 6,000 characters. Shorten it before translating.';
  }
  let historyRevision = 0, nextOffset = 0, searchTimer = null;
  function showResult(result) {
    $('translator-output').textContent = result.text;
    $('translator-tools').replaceChildren();
    const voice = window.MaishaSpeech.swahiliVoice();
    const speak = window.MaishaSpeech.createButton(result.text, voice);
    speak.addEventListener('click', () => dialog.close());
    $('translator-tools').append(copyButton(result.text, 'Copy Kiswahili translation'), speak, window.MaishaSpeech.createDownloadButton(result.text, voice));
    $('translator-result').hidden = false;
  }
  async function loadSaved(id) {
    cancel(); clearResult(); const token = revision;
    $('translator-status').textContent = 'Opening saved translation…';
    try {
      const response = await fetch('/api/translations/' + encodeURIComponent(id), {cache: 'no-store'});
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'Could not open translation.');
      if (token !== revision) return;
      source.value = result.source_text; count(); showResult(result);
      $('translator-status').textContent = 'Saved translation · ' + new Date(result.created_at).toLocaleString();
      $('translation-history').open = false;
    } catch (error) { if (token === revision) $('translator-status').textContent = error.message || 'Could not open saved translation.'; }
  }
  async function loadHistory(append = false) {
    const token = ++historyRevision;
    const offset = append ? nextOffset : 0;
    $('translation-history-status').textContent = 'Loading saved translations…';
    $('translation-history-more').hidden = true;
    if (!append) $('translation-history-list').replaceChildren();
    try {
      const params = new URLSearchParams({q: $('translation-search').value.trim(), offset: String(offset)});
      const response = await fetch('/api/translations?' + params, {cache: 'no-store'});
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'Could not load saved translations.');
      if (token !== historyRevision) return;
      result.translations.forEach(item => {
        const button = element('button', 'saved-translation'); button.type = 'button';
        button.append(element('strong', '', item.source_text), element('span', '', item.text), element('time', '', new Date(item.created_at).toLocaleString()));
        button.addEventListener('click', () => loadSaved(item.id)); $('translation-history-list').append(button);
      });
      nextOffset = result.next_offset;
      $('translation-history-more').hidden = !result.has_more;
      $('translation-history-status').textContent = nextOffset ? 'Select a translation to reopen it.' : ($('translation-search').value.trim() ? 'No matching translations.' : 'No saved translations yet. Your next translation will save automatically.');
    } catch (error) { if (token === historyRevision) $('translation-history-status').textContent = error.message || 'Could not load saved translations. Try reopening history.'; }
  }
  $('translation-history').addEventListener('toggle', () => { if ($('translation-history').open) loadHistory(); });
  $('translation-history-more').addEventListener('click', () => loadHistory(true));
  $('translation-search').addEventListener('input', () => { historyRevision++; clearTimeout(searchTimer); searchTimer = setTimeout(() => loadHistory(), 250); });
  $('open-translator').addEventListener('click', () => { if (!dialog.open) { dialog.showModal(); source.focus(); } });
  $('translator-cancel').addEventListener('click', () => { cancel(); $('translator-status').textContent = 'Translation cancelled. Your text is still here.'; });
  $('translator-close').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => { cancel(); });
  source.addEventListener('input', () => { cancel(); clearResult(); count(); $('translator-status').textContent = ''; });
  $('translator-form').addEventListener('submit', async event => {
    event.preventDefault(); if (controller) return;
    const text = source.value.trim(); if (!text || text.length > 6000) return;
    const job = new AbortController(); controller = job; const token = ++revision;
    clearResult(); $('translator-cancel').hidden = false;
    slowTimer = setTimeout(() => { if (token === revision) $('translator-status').textContent = 'The free translation service is taking longer than usual. You can wait or cancel and try again.'; }, 10000);
    $('translator-submit').disabled = true; $('translator-submit').textContent = 'Translating…'; $('translator-status').textContent = 'Translating into Kiswahili…';
    try {
      const response = await fetch('/api/translate', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': state.csrf_token}, body: JSON.stringify({text}), signal: job.signal});
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result.error || 'Translation failed. Please try again.');
      if (typeof result.text !== 'string' || !result.text.trim()) throw new Error('No translation returned. Please try again.');
      if (token !== revision) return;
      showResult(result);
      $('translator-status').textContent = 'Translation saved. Open Saved translations to find it again.';
      loadHistory();
    } catch (error) { if (token === revision && error.name !== 'AbortError') $('translator-status').textContent = error.message || 'Connection lost. Please try again.'; }
    finally { if (token === revision) { clearTimeout(slowTimer); $('translator-cancel').hidden = true; controller = null; $('translator-submit').disabled = false; $('translator-submit').textContent = 'Translate to Kiswahili'; } }
  });
  window.MaishaTranslator = {open};
})();
