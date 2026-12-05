'use strict';
const state = JSON.parse(document.getElementById('initial-state').textContent);
const $ = id => document.getElementById(id);
const conversation = $('conversation'), input = $('message');
let busy = false, dialogChat = null;
try { document.body.classList.toggle('light', localStorage.getItem('maisha-theme') === 'light'); } catch (_) {}
function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}
function showError(message, retry = false) {
  $('error-text').textContent = message;
  $('error').hidden = false;
  $('retry').hidden = !retry;
}
async function api(url, data = {}) {
  const response = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': state.csrf_token}, body: JSON.stringify(data)});
  let result;
  try { result = await response.json(); } catch (_) { throw new Error('The server returned an unexpected response. Please try again.'); }
  if (!response.ok) throw new Error(result.error || 'Something went wrong. Please try again.');
  return result;
}
function setBusy(value) {
  busy = value;
  input.disabled = value;
  $('send').disabled = value || !input.value.trim();
  $('send').firstChild.textContent = value ? 'Thinking… ' : 'Send ';
  $('status').textContent = value ? 'Working on your answer…' : 'Reasoning enabled';
  $('new-chat').disabled = value;
  document.querySelectorAll('.chat-actions button').forEach(button => button.disabled = value);
}
function copyIcon(copied = false) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  for (const [key, value] of Object.entries({viewBox: '0 0 24 24', width: '18', height: '18', fill: 'none', stroke: 'currentColor', 'stroke-width': '1.7', 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true'})) svg.setAttribute(key, value);
  const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  path.setAttribute('d', copied ? 'm5 12 4 4L19 6' : 'M9 5V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-1M4 8h9a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V10a2 2 0 0 1 2-2Z');
  svg.append(path);
  return svg;
}
function copyButton(text, label) {
  const button = element('button', 'copy'); button.type = 'button';
  button.setAttribute('aria-label', label); button.title = label;
  button.append(copyIcon());
  button.addEventListener('click', () => copyText(text, button, label));
  return button;
}
async function copyText(text, button, label) {
  try {
    await navigator.clipboard.writeText(text);
    button.replaceChildren(copyIcon(true), element('span', 'copy-feedback', 'Copied'));
    button.setAttribute('aria-label', 'Copied'); button.title = 'Copied';
    button.disabled = true;
    setTimeout(() => { button.replaceChildren(copyIcon()); button.setAttribute('aria-label', label); button.title = label; button.disabled = false; }, 1500);
  } catch (_) { showError('Could not copy automatically. Select the text to copy it.'); }
}
function inline(container, text) {
  const tokens = text.split(/(`[^`\n]+`|\*\*[^*]+\*\*|\[[^\]]+\]\(https?:\/\/[^\s)]+\))/g);
  tokens.forEach(token => {
    if (token.startsWith('`') && token.endsWith('`')) container.append(element('code', 'inline-code', token.slice(1, -1)));
    else if (token.startsWith('**') && token.endsWith('**')) container.append(element('strong', '', token.slice(2, -2)));
    else {
      const link = token.match(/^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/);
      if (link) { const anchor = element('a', 'response-link', link[1]); anchor.href = link[2]; anchor.target = '_blank'; anchor.rel = 'noopener noreferrer'; container.append(anchor); }
      else container.append(document.createTextNode(token));
    }
  });
}
function prose(container, text) {
  let list = null, paragraph = null;
  text.split('\n').forEach(line => {
    if (!line.trim()) { list = null; paragraph = null; return; }
    if (/^ {0,3}(?:(?:- *){3,}|(?:\* *){3,}|(?:_ *){3,})$/.test(line)) {
      container.append(element('hr')); list = null; paragraph = null; return;
    }
    const heading = line.match(/^(#{1,6})\s+(.+)$/);
    const bullet = line.match(/^\s*(?:([-*])|([0-9]+)[.)])\s+(.+)$/);
    if (heading) { const node = element('h' + Math.min(heading[1].length + 1, 6)); inline(node, heading[2]); container.append(node); paragraph = null; list = null; }
    else if (bullet) {
      const tag = bullet[2] ? 'OL' : 'UL';
      if (!list || list.tagName !== tag) { list = element(tag.toLowerCase()); if (bullet[2]) list.start = Number(bullet[2]); container.append(list); }
      const item = element('li'); inline(item, bullet[3]); list.append(item); paragraph = null;
    } else if (line.startsWith('> ')) { const quote = element('blockquote'); inline(quote, line.slice(2)); container.append(quote); list = null; paragraph = null; }
    else { list = null; if (!paragraph) { paragraph = element('p'); container.append(paragraph); } else paragraph.append(document.createTextNode('\n')); inline(paragraph, line); }
  });
}
function appendContent(container, text) {
  // All output uses text nodes, including Markdown; model HTML is never executed.
  text.split(/```/).forEach((section, index) => {
    if (index % 2) {
      const newline = section.indexOf('\n');
      const language = newline >= 0 ? section.slice(0, newline).trim() : '';
      const code = newline >= 0 ? section.slice(newline + 1).replace(/\n$/, '') : section;
      const label = element('div', 'code-label', language || 'Code');
      label.append(copyButton(code, 'Copy code'));
      const pre = element('pre'); pre.append(element('code', '', code)); container.append(label, pre);
    } else prose(container, section);
  });
}
function messageNode(message) {
  const node = element('article', 'message ' + (message.role === 'user' ? 'user' : 'assistant'));
  const body = element('div', 'message-body');
  if (message.role === 'user') { body.textContent = message.content; node.append(body); }
  else {
    const label = element('div', 'assistant-label'); label.append(element('span', 'mini-mark', 'm'), element('span', '', 'Maisha'));
    appendContent(body, message.content || '');
    const tools = element('div', 'message-tools');
    tools.append(copyButton(message.content || '', 'Copy response'), window.MaishaSpeech.createButton(message.content || ''), window.MaishaSpeech.createDownloadButton(message.content || ''));
    const translate = element('button', 'copy', 'Kiswahili'); translate.type = 'button'; translate.title = 'Translate response to Kiswahili'; translate.setAttribute('aria-label', translate.title);
    translate.addEventListener('click', () => window.MaishaTranslator.open(message.content || '')); tools.append(translate);
    node.append(label, body, tools);
  }
  return node;
}
function renderMessages() {
  window.MaishaSpeech.stop();
  window.MaishaSpeech.cancelDownload();
  conversation.replaceChildren();
  if (!state.messages.length) {
    const welcome = element('section', 'welcome');
    welcome.append(element('div', 'eyebrow', 'A LITTLE CLARITY, EVERY DAY'));
    const title = element('h1', '', 'Big ideas. Small questions.'); title.append(document.createElement('br'), element('span', '', 'Let’s work through it.'));
    welcome.append(title, element('p', '', 'Your space to explore, create, and make sense of things. Where shall we start?'));
    const suggestions = element('div', 'suggestions');
    [ ['✧', 'Make something', 'Find the words for your next idea', 'Help me brainstorm a creative project I can start this weekend.'], ['⌘', 'Figure it out', 'Break a big problem into small steps', 'Help me break down a difficult problem. Ask me what I am working on.'], ['◉', 'Learn something', 'Follow your curiosity a little further', 'Teach me something surprising about how the world works.'] ].forEach(([icon, title, subtitle, prompt]) => {
      const button = element('button', 'suggestion'); button.type = 'button';
      button.append(element('span', '', icon), document.createTextNode(title), element('small', '', subtitle));
      button.addEventListener('click', () => { input.value = prompt; resize(); input.focus(); }); suggestions.append(button);
    });
    welcome.append(suggestions); conversation.append(welcome);
  } else state.messages.forEach(message => conversation.append(messageNode(message)));
  conversation.scrollTop = conversation.scrollHeight;
}
function renderChats() {
  const list = $('chat-list'); list.replaceChildren();
  const query = $('search').value.toLowerCase();
  const chats = state.chats.filter(chat => chat.title.toLowerCase().includes(query));
  chats.forEach(chat => {
    const row = element('div', 'chat-row' + (chat.id === state.chat_id ? ' active' : ''));
    const link = element('a', 'chat-link', chat.title); link.href = '/load/' + encodeURIComponent(chat.id); link.title = chat.title;
    link.addEventListener('click', event => { if (busy) event.preventDefault(); });
    if (chat.id === state.chat_id) link.setAttribute('aria-current', 'page');
    const actions = element('div', 'chat-actions');
    const rename = element('button', '', '✎'); rename.type = 'button'; rename.setAttribute('aria-label', 'Rename ' + chat.title);
    rename.addEventListener('click', () => { dialogChat = chat; $('chat-title').value = chat.title; $('rename-dialog').showModal(); $('chat-title').focus(); });
    const remove = element('button', '', '×'); remove.type = 'button'; remove.setAttribute('aria-label', 'Delete ' + chat.title);
    remove.addEventListener('click', () => { dialogChat = chat; $('delete-dialog').showModal(); });
    actions.append(rename, remove); row.append(link, actions); list.append(row);
  });
  if (!chats.length) list.append(element('p', 'history-empty', query ? 'No matching conversations.' : 'Your conversations will appear here. Start with a question.'));
}
function resize() { input.style.height = 'auto'; input.style.height = Math.min(input.scrollHeight, 200) + 'px'; $('send').disabled = busy || !input.value.trim(); }
async function send(event) {
  event?.preventDefault();
  const text = input.value.trim(); if (busy || !text) return;
  closeSidebar();
  window.MaishaSpeech.stop();
  $('error').hidden = true; setBusy(true);
  if (!state.messages.length) conversation.replaceChildren();
  conversation.append(messageNode({role: 'user', content: text}));
  const waiting = element('div', 'message thinking', 'Maisha is thinking'); conversation.append(waiting); conversation.scrollTop = conversation.scrollHeight;
  try {
    const result = await api('/api/messages', {message: text, chat_id: state.chat_id});
    Object.assign(state, result); input.value = ''; renderMessages(); renderChats();
  } catch (error) { renderMessages(); showError(error.message || 'Connection lost. Your draft is still here.', true); }
  finally { setBusy(false); resize(); input.focus(); }
}
$('composer').addEventListener('submit', send);
input.addEventListener('input', resize);
input.addEventListener('keydown', event => { if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) { event.preventDefault(); send(); } });
$('retry').addEventListener('click', send);
$('new-chat').addEventListener('click', async () => {
  if (busy) return;
  try { await api('/new'); state.chat_id = null; state.messages = []; input.value = ''; $('error').hidden = true; renderMessages(); renderChats(); resize(); closeSidebar(); input.focus(); }
  catch (error) { showError(error.message); }
});
$('search').addEventListener('input', renderChats);
$('rename-form').addEventListener('submit', async event => {
  event.preventDefault(); const target = dialogChat, title = $('chat-title').value.trim(); if (!title) return;
  const button = event.submitter; button.disabled = true;
  try { await api('/rename/' + encodeURIComponent(target.id), {title}); target.title = title; renderChats(); $('rename-dialog').close(); }
  catch (error) { $('rename-dialog').close(); showError(error.message); } finally { button.disabled = false; }
});
$('delete-form').addEventListener('submit', async event => {
  event.preventDefault(); const target = dialogChat, button = event.submitter; button.disabled = true;
  try { await api('/delete/' + encodeURIComponent(target.id)); state.chats = state.chats.filter(chat => chat.id !== target.id); if (state.chat_id === target.id) { state.chat_id = null; state.messages = []; renderMessages(); } renderChats(); $('delete-dialog').close(); }
  catch (error) { $('delete-dialog').close(); showError(error.message); } finally { button.disabled = false; }
});
$('cancel-rename').addEventListener('click', () => $('rename-dialog').close());
$('cancel-delete').addEventListener('click', () => $('delete-dialog').close());
function syncSidebar() { $('sidebar').inert = window.matchMedia('(max-width: 700px)').matches && !document.body.classList.contains('sidebar-open'); }
function closeSidebar() { document.body.classList.remove('sidebar-open'); $('overlay').hidden = true; $('menu').setAttribute('aria-expanded', 'false'); syncSidebar(); }
$('menu').addEventListener('click', () => { const open = document.body.classList.toggle('sidebar-open'); $('overlay').hidden = !open; $('menu').setAttribute('aria-expanded', String(open)); syncSidebar(); });
$('overlay').addEventListener('click', closeSidebar);
document.addEventListener('keydown', event => { if (event.key === 'Escape') closeSidebar(); if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') { event.preventDefault(); $('new-chat').click(); } });
$('theme').addEventListener('click', () => { const light = document.body.classList.toggle('light'); try { localStorage.setItem('maisha-theme', light ? 'light' : 'dark'); } catch (_) {} });
window.matchMedia('(max-width: 700px)').addEventListener('change', () => { closeSidebar(); syncSidebar(); });
syncSidebar();
renderMessages(); renderChats(); resize();
