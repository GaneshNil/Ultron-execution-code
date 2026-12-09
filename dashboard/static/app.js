(()=>{
'use strict';
let ws, emergency = false, reminders = [];
const $ = id => document.getElementById(id);
const local = location.protocol === 'file:';
if (local) {
  document.querySelectorAll('[data-action="toggleVoiceListening"], [data-action="openModal-files"]')
    .forEach(button => { button.style.display = 'none'; });
}
const proof = local ? '' : sessionStorage.getItem('ultron_proof') || '';
const api = (path, options = {}) => fetch(path, {...options, headers: {...options.headers, 'X-Ultron-Session':proof}});
let audioSocket, audioContext, phoneStream, capturePending = false;
const esc = v => String(v).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

const say = {
  MUTED: 'MICROPHONE MUTED',
  LISTENING: 'LISTENING FOR VOICE INPUT',
  THINKING: 'PROCESSING NEURAL RESPONSE',
  PROCESSING: 'PROCESSING NEURAL RESPONSE',
  SPEAKING: 'ULTRON SPEAKING',
  EMERGENCY: 'CRITICAL OVERLOAD — ALL SYSTEMS SHUT DOWN'
};

// --- HOLOGRAPHIC MATRIX SPECTRUM THEMES ---
window.setUltronTheme = (themeName) => {
  document.body.className = document.body.className.replace(/theme-\S+/g, '');
  if (themeName !== 'ultron') {
    document.body.classList.add(`theme-${themeName}`);
  }
  localStorage.setItem('ultron_theme', themeName);
  const themeBox = $('theme-select-box');
  if (themeBox) themeBox.value = themeName;
  showToast('MATRIX SPECTRUM', `Theme switched to ${themeName.toUpperCase()}`);
  window.dispatchEvent(new CustomEvent('ultron-theme-change', { detail: { theme: themeName } }));
};

// --- ULTRON VOICE & AUDIO EMERGENCY ENGINE ---
function speakUltronEmergency(text) {
  if (!('speechSynthesis' in window)) return;
  try {
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    window.speechSynthesis.speak(utter);
  } catch (e) {
    console.warn('SpeechSynthesis error:', e);
  }
}

if ('speechSynthesis' in window) {
  window.speechSynthesis.onvoiceschanged = () => window.speechSynthesis.getVoices();
}

function playEmergencySiren() {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const osc1 = ctx.createOscillator();
    const osc2 = ctx.createOscillator();
    const gain = ctx.createGain();

    osc1.type = 'sawtooth';
    osc2.type = 'square';

    const now = ctx.currentTime;

    osc1.frequency.setValueAtTime(800, now);
    osc1.frequency.linearRampToValueAtTime(450, now + 0.35);
    osc1.frequency.linearRampToValueAtTime(800, now + 0.7);
    osc1.frequency.linearRampToValueAtTime(450, now + 1.05);
    osc1.frequency.linearRampToValueAtTime(800, now + 1.4);

    osc2.frequency.setValueAtTime(400, now);
    osc2.frequency.linearRampToValueAtTime(220, now + 0.35);
    osc2.frequency.linearRampToValueAtTime(400, now + 0.7);
    osc2.frequency.linearRampToValueAtTime(220, now + 1.05);

    gain.gain.setValueAtTime(0.2, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 1.7);

    osc1.connect(gain);
    osc2.connect(gain);
    gain.connect(ctx.destination);

    osc1.start(now);
    osc2.start(now);
    osc1.stop(now + 1.7);
    osc2.stop(now + 1.7);
  } catch (e) {
    console.warn('Siren audio error:', e);
  }
}

// --- OPTIMIZED PERSISTENT REMINDER MATRIX & ALARM ENGINE ---
let reminderStorageError;

function loadReminders() {
  try {
    const saved = localStorage.getItem('ultron_reminders');
    const entries = saved == null ? [] : JSON.parse(saved);
    if (!Array.isArray(entries)) throw Error('Invalid reminder list');
    reminders = entries.filter(r => r && typeof r.title === 'string' &&
      typeof r.time === 'string' && Number.isFinite(Date.parse(r.time)) &&
      (r.done === undefined || typeof r.done === 'boolean'));
    if (reminders.length === entries.length) return;
  } catch {
    reminders = [];
  }
  reminderStorageError = 'Saved reminders could not be read. Existing data was preserved.';
}

function saveRemindersToStorage(next) {
  if (!reminderStorageError) {
    try {
      localStorage.setItem('ultron_reminders', JSON.stringify(next));
    } catch {
      reminderStorageError = 'Could not save the change in this browser. Reload to retry.';
      renderReminders();
    }
  }
  if (reminderStorageError) {
    showToast('REMINDER STORAGE', reminderStorageError);
    return false;
  }
  reminders = next;
  renderReminders();
  return true;
}

let remFilter = 'all';
window.setRemFilter = (f) => {
  remFilter = f;
  document.querySelectorAll('.rem-tab').forEach(b => b.classList.remove('active'));
  const activeBtn = $(`tab-rem-${f}`);
  if (activeBtn) activeBtn.classList.add('active');
  renderReminders();
};

window.addQuickReminder = (title, minutes) => {
  const dt = new Date(Date.now() + minutes * 60000);
  const localIso = new Date(dt.getTime() - dt.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  const reminder = {
    id: Date.now(),
    title,
    time: localIso,
    prio: 'med',
    cat: 'Personal',
    done: false
  };
  if (!saveRemindersToStorage([...reminders, reminder])) return;
  showToast('QUICK REMINDER SET', `${title} in ${minutes} minutes.`);
};

window.saveNewReminder = () => {
  const titleInput = $('rem-title-input');
  const timeInput = $('rem-time-input');
  const title = titleInput.value.trim();
  if (!title) return showToast('REMINDER ERROR', 'Please enter a reminder title.');

  let timeVal = timeInput.value;
  if (!timeVal) {
    const dt = new Date(Date.now() + 30 * 60000);
    timeVal = new Date(dt.getTime() - dt.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  }

  if (!Number.isFinite(Date.parse(timeVal))) {
    return showToast('REMINDER ERROR', 'Please enter a valid date and time.');
  }
  const reminder = {
    id: Date.now(),
    title,
    time: timeVal,
    prio: $('rem-prio-select').value || 'med',
    cat: $('rem-cat-select').value || 'Personal',
    done: false
  };

  if (!saveRemindersToStorage([...reminders, reminder])) return;
  titleInput.value = '';
  showToast('REMINDER SAVED', `"${title}" registered.`);
};

window.renderReminders = () => {
  const container = $('reminders-list-box');
  if (!container) return;

  const prioBadges = { high: '🔴 HIGH', med: '🟡 MED', low: '🔵 LOW' };

  const filtered = [...reminders.entries()].filter(([, r]) => {
    if (remFilter === 'active') return !r.done;
    if (remFilter === 'high') return r.prio === 'high' && !r.done;
    if (remFilter === 'done') return r.done;
    return true;
  });
  const activeCount = reminders.filter(r => !r.done).length;
  const remBtn = $('reminders-badge');
  if (remBtn) {
    remBtn.textContent = reminderStorageError ? 'Reminders unavailable' :
      activeCount > 0 ? `Reminders (${activeCount})` : 'Reminders';
  }
  if (reminderStorageError && !filtered.length) {
    container.textContent = reminderStorageError;
    return;
  }

  if (filtered.length === 0) {
    container.innerHTML = '<div style="color:var(--m);padding:14px;text-align:center">No reminders found in this view.</div>';
    return;
  }

  container.innerHTML = filtered.map(([origIndex, r]) => {
    const priority = typeof r.prio === 'string' && Object.hasOwn(prioBadges, r.prio) ? prioBadges[r.prio] : 'MED';
    const category = typeof r.cat === 'string' ? r.cat : 'Personal';
    const dateFormatted = new Date(r.time).toLocaleString([], { dateStyle: 'short', timeStyle: 'short' });
    return `
      <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid rgba(255,94,103,.15);${r.done ? 'opacity:0.5;text-decoration:line-through' : ''}">
        <div>
          <strong style="color:var(--h);font-size:11px">${esc(r.title)}</strong>
          <span style="font-size:9px;margin-left:6px;padding:1px 4px;border:1px solid var(--l);border-radius:2px">${priority}</span>
          <span style="font-size:9px;margin-left:4px;color:var(--m)">[${esc(category)}]</span>
          <br><span style="font-size:10px;color:var(--m)">📅 ${dateFormatted}</span>
        </div>
        <div style="display:flex;gap:4px">
          ${!r.done ? `<button class="btn" style="padding:2px 6px;font-size:9px" data-action="snoozeReminder" data-index="${origIndex}">+5m</button>` : ''}
          <button class="btn" style="padding:2px 6px;font-size:9px" data-action="toggleReminderDone" data-index="${origIndex}">${r.done ? 'Undo' : 'Done'}</button>
          <button class="btn" style="padding:2px 6px;font-size:9px" data-action="deleteReminder" data-index="${origIndex}">✕</button>
        </div>
      </div>
    `;
  }).join('');

};

window.snoozeReminder = (idx, mins) => {
  if (!reminders[idx]) return;
  const curr = new Date(reminders[idx].time).getTime() || Date.now();
  const newTime = new Date(curr + mins * 60000);
  const time = new Date(newTime.getTime() - newTime.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  const next = reminders.slice();
  next[idx] = {...next[idx], time, done: false};
  if (!saveRemindersToStorage(next)) return;
  showToast('REMINDER SNOOZED', `"${reminders[idx].title}" snoozed for ${mins} mins.`);
};

window.toggleReminderDone = (idx) => {
  if (!reminders[idx]) return;
  const next = reminders.slice();
  next[idx] = {...next[idx], done: !next[idx].done};
  saveRemindersToStorage(next);
};

window.deleteReminder = (idx) => {
  if (!reminders[idx]) return;
  if (!saveRemindersToStorage(reminders.filter((_, index) => index !== idx))) return;
  showToast('REMINDER DELETED', 'Reminder removed.');
};

function playReminderChime() {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const now = ctx.currentTime;

    [523.25, 659.25, 783.99, 1046.50].forEach((freq, i) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(freq, now + i * 0.12);
      gain.gain.setValueAtTime(0.15, now + i * 0.12);
      gain.gain.exponentialRampToValueAtTime(0.001, now + i * 0.12 + 0.4);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now + i * 0.12);
      osc.stop(now + i * 0.12 + 0.4);
    });
  } catch (e) {}
}

function checkActiveReminders() {
  if (reminderStorageError) return;
  const nowMs = Date.now();
  const due = reminders.filter(r => !r.done && Date.parse(r.time) <= nowMs);
  if (!due.length) return;
  const dueSet = new Set(due);
  if (!saveRemindersToStorage(reminders.map(r => dueSet.has(r) ? {...r, done: true} : r))) return;
  for (const r of due) {
    playReminderChime();
    speakUltronEmergency(`Attention! Reminder alert: ${r.title}`);
    showToast('⏰ REMINDER ALERT!', r.title);
    addMemoryLog(`REMINDER TRIGGERED: ${r.title}`);
  }
}
setInterval(checkActiveReminders, 4000);

window.showToast = (title, msg) => {
  let x = document.createElement('div');
  x.className = 'toast';
  x.innerHTML = `<strong>${esc(title)}</strong>${esc(msg)}`;
  $('toasts').append(x);
  setTimeout(() => x.remove(), 4200);
};

window.addMemoryLog = t => {
  let x = document.createElement('div');
  x.innerHTML = `<strong>${new Date().toLocaleTimeString()}</strong> ${esc(t)}`;
  $('memory-log-list').prepend(x);
  $('interaction-log').prepend(x.cloneNode(true));
};

window.addChatMessage = (speaker, text) => {
  let x = document.createElement('div'), user = /YOU|USER/i.test(speaker);
  x.className = `msg ${user ? 'user' : ''}`;
  x.innerHTML = `<strong>${user ? 'YOU' : 'ULTRON'}</strong> ${esc(text)}`;
  $('chat-feed').append(x);
  $('chat-feed').scrollTop = 999999;
};

window.updateAIState = s => {
  s = String(s || 'LISTENING').toUpperCase();
  if (emergency) {
    s = 'EMERGENCY';
  }
  $('ai-state-disp').textContent = say[s] || s;
  $('voice-status-lbl').textContent = say[s] || s;
  $('mode-readout').textContent = s;
  $('voice-readout').textContent = s === 'SPEAKING' ? 'ACTIVE' : s === 'MUTED' ? 'MUTED' : s === 'EMERGENCY' ? 'OFFLINE' : 'READY';
  $('sys-status-badge').textContent = s === 'EMERGENCY' ? 'CRITICAL OVERLOAD — ALL SYSTEMS SHUT DOWN' : s === 'THINKING' ? 'THINKING' : 'CORE ONLINE';
  $('voice-mic-btn').classList.toggle('listening', s === 'LISTENING' || s === 'SPEAKING');
  $('voice-bar').style.setProperty('--v', s === 'SPEAKING' ? '96%' : s === 'LISTENING' ? '64%' : s === 'THINKING' ? '45%' : s === 'EMERGENCY' ? '0%' : '18%');
  window.__ultronState = s;
  window.dispatchEvent(new CustomEvent('ultron-state', { detail: { state: s } }));
};

window.openModal = id => {
  $(id).classList.add('active');
  if (id === 'files') refreshFiles();
};
window.closeModal = id => $(id).classList.remove('active');

let playback, playbackAt = 0;
function enablePlayback() {
  if (!local && window.AudioContext) {
    playback ||= new AudioContext();
    playback.resume().catch(() => {});
  }
}
function playReply(bytes) {
  if (!playback || playback.state !== 'running' || bytes.byteLength % 2) return;
  const pcm = new Int16Array(bytes);
  if (!pcm.length || playbackAt > playback.currentTime + 5) return;
  const buffer = playback.createBuffer(1, pcm.length, 24000);
  buffer.getChannelData(0).set(Float32Array.from(pcm, x => x / 32768));
  const src = playback.createBufferSource();
  src.buffer = buffer;
  src.connect(playback.destination);
  playbackAt = Math.max(playbackAt, playback.currentTime);
  src.start(playbackAt);
  playbackAt += buffer.duration;
}
window.sendBackendCommand = async t => {
  if (!t) return;
  enablePlayback();
  if (local) {
    document.title = 'CMD:' + t;
    setTimeout(() => {document.title = 'ULTRON';}, 50);
    return;
  }
  try {
    const r = await api('/api/command', {method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify({text:t})});
    if (!r.ok) { updateAIState('READY'); showToast('COMMAND', 'Session or chat permission unavailable.'); }
  } catch { updateAIState('READY'); showToast('COMMAND', 'Disconnected.'); }
};

function stopPhoneMic() {
  const socket = audioSocket;
  audioSocket = null;
  if (socket) { socket.onclose = null; socket.close(); }
  phoneStream?.getTracks().forEach(t => t.stop());
  phoneStream = null;
  if (audioContext) audioContext.close().catch(() => {});
  audioContext = null;
  $('voice-mic-btn').textContent = '◉';
}

window.toggleVoiceListening = async () => {
  if (local) return showToast('MICROPHONE', 'Use PC mic on the native toolbar.');
  if (phoneStream) return stopPhoneMic();
  if (capturePending) return;
  enablePlayback();
  capturePending = true;
  try {
    const r = await api('/api/session');
    if (!r.ok || !(await r.json()).capabilities.includes('microphone')) throw Error();
    phoneStream = await navigator.mediaDevices.getUserMedia({audio:true});
    audioContext = new AudioContext({sampleRate:16000});
    if (audioContext.sampleRate !== 16000) throw Error();
    const source = audioContext.createMediaStreamSource(phoneStream);
    const pcm = audioContext.createScriptProcessor(2048, 1, 1);
    const url = new URL('/ws/phone-audio', location.href);
    url.protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
    audioSocket = new WebSocket(url, ['ultron-v1', proof]);
    audioSocket.onclose = stopPhoneMic;
    audioSocket.onerror = stopPhoneMic;
    pcm.onaudioprocess = e => {
      if (audioSocket?.readyState !== 1 || audioSocket.bufferedAmount > 16384) return;
      const raw = e.inputBuffer.getChannelData(0);
      audioSocket.send(Int16Array.from(raw, v => Math.max(-1, Math.min(1, v)) * 32767).buffer);
    };
    source.connect(pcm); pcm.connect(audioContext.destination);
    await audioContext.resume();
    $('voice-mic-btn').textContent = 'Stop phone mic';
  } catch {
    stopPhoneMic();
    showToast('MICROPHONE', 'Phone audio requires microphone permission, pairing and trusted transport.');
  } finally { capturePending = false; }
};
window.addEventListener('pagehide', stopPhoneMic);

window.sendChatMessage = () => {
  let input = $('chat-input-field'), t = input.value.trim();
  if (t) {
    addChatMessage('YOU', t);
    input.value = '';
    updateAIState('THINKING');
    sendBackendCommand(t);
  }
};

window.triggerPowerAction = a => {
  if (a === 'RESTART') {
    showToast('VISUAL CORE', 'Restarting holographic renderer.');
    setTimeout(() => location.reload(), 450);
  }
};

window.uploadSelectedFile = async () => {
  let f = $('file-upload-input').files?.[0];
  if (!f) return showToast('TRANSFER', 'Choose a file first.');
  try {
    if (local) return showToast('FILES', 'Use Workspace on the desktop toolbar.');
    const r = await api('/api/upload', {method:'POST', headers:{'X-Filename':f.name}, body:f});
    if (!r.ok) {
      const messages = {401:'Pair again or enable file access.',403:'Transfer denied.',409:'Filename conflict or workspace full.',
        413:'File exceeds 2 MiB.',422:'Unsupported filename.',429:'Transfer limit reached. Try later.'};
      throw Error(messages[r.status] || 'Transfer unavailable.');
    }
    const d = await r.json();
    showToast('TRANSFER COMPLETE', d.name);
    refreshFiles();
  } catch (e) {
    showToast('TRANSFER FAILED', e.message || 'Unable to upload.');
  }
};

window.refreshFiles = async () => {
  if (local) return;
  try {
    let r = await api('/api/files'), d = await r.json();
    if (!r.ok) throw Error();
    const grid = $('file-grid-container');
    grid.replaceChildren();
    for (const file of d.files) {
      const link = document.createElement('a');
      link.textContent = file.name + ' (' + file.size + ' bytes)';
      link.href = '/uploads/' + encodeURIComponent(file.name);
      link.download = file.name;
      link.onclick = async e => {
        e.preventDefault();
        try {
          const r = await api('/uploads/' + encodeURIComponent(file.name));
          if (!r.ok) throw Error();
          const url = URL.createObjectURL(await r.blob());
          const save = document.createElement('a');
          save.href = url; save.download = file.name; save.click();
          setTimeout(() => URL.revokeObjectURL(url), 1000);
        } catch { showToast('TRANSFER', 'Download unavailable.'); }
      };
      grid.append(link, document.createElement('br'));
    }
    if (!d.files.length) grid.textContent = 'No uploaded files.';
  } catch {
    $('file-grid-container').textContent = 'Remote file list unavailable.';
  }
};

window.receiveTelemetry = m => receive(m);
const workflowStates = {
  awaiting_approval: 'Awaiting approval', running: 'Running', paused: 'Paused',
  cancelling: 'Cancelling', completed: 'Completed', partially_completed: 'Partially completed',
  failed: 'Failed', cancelled: 'Cancelled', interrupted: 'Interrupted', blocked: 'Blocked'
};
function receive(m) {
  if (m.type === 'workflow') {
    if (typeof m.state !== 'string' || !Object.hasOwn(workflowStates, m.state) || !Number.isInteger(m.finished)
        || !Number.isInteger(m.total) || m.total < 1 || m.total > 12
        || m.finished < 0 || m.finished > m.total) return;
    $('workflow-label').hidden = false;
    $('workflow-readout').hidden = false;
    $('workflow-readout').textContent = `${workflowStates[m.state]} · ${m.finished}/${m.total}`;
    return;
  }
  if (m.type === 'assistant_response') updateAIState('READY');
  if (m.state || m.type === 'state') updateAIState(m.state || m.type);
  if (m.speaker || ['log', 'speech_recognized', 'assistant_response', 'sys'].includes(m.type)) {
    let who = (m.speaker || (m.type === 'speech_recognized' ? 'USER' : 'ULTRON')).toUpperCase(), text = m.text || '';
    if (text) {
      addChatMessage(who, text);
      addMemoryLog(`${who}: ${text}`);
      if (/ULTRON|ASSISTANT/.test(who)) showToast('ULTRON VOICE', text);
    }
  }
  if (!emergency) {
    if (m.cpu !== undefined) {
      $('cpu-load-val').textContent = `${m.cpu}%`;
      $('cpu-bar').style.setProperty('--v', `${m.cpu}%`);
    }
    if (m.mem !== undefined) $('ram-pct-lbl').textContent = `${m.mem}%`;
  }
}

async function connect() {
  if (local) {
    $('net-status').textContent = 'DESKTOP';
    return;
  }
  try {
    const session = await api('/api/session');
    if (session.status === 401) return location.replace('/login');
    if (!session.ok) throw Error();
  } catch { $('net-status').textContent = 'DISCONNECTED'; return; }
  let p = location.protocol === 'https:' ? 'wss:' : 'ws:';
  ws = new WebSocket(p + '//' + location.host + '/ws', ['ultron-v1', proof]);
  ws.onopen = () => {
    $('net-status').textContent = emergency ? 'OFFLINE (SHUTDOWN)' : 'STABLE';
    showToast('BACKEND CONNECTED', 'ULTRON neural core online.');
  };
  ws.binaryType = 'arraybuffer';
  ws.onmessage = e => {
    if (e.data instanceof ArrayBuffer) { playReply(e.data); return; }
    try { receive(JSON.parse(e.data)); } catch {}
  };
  ws.onclose = () => {
    $('workflow-label').hidden = true;
    $('workflow-readout').hidden = true;
    if (playback) playback.close().catch(() => {});
    playback = null; playbackAt = 0;
    stopPhoneMic();
    $('net-status').textContent = 'RECONNECTING';
    setTimeout(connect, 2000);
  };
}

function clock() {
  let d = new Date;
  $('clock-time').textContent = d.toLocaleTimeString();
  $('clock-date').textContent = d.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: '2-digit' }).toUpperCase();
}

document.addEventListener('keydown', e => {
  if (e.key === 'Escape') document.querySelectorAll('.modal.active').forEach(x => x.classList.remove('active'));
  if (e.ctrlKey && e.key.toLowerCase() === 'k') {
    e.preventDefault();
    openModal('chat');
    $('chat-input-field').focus();
  }
});

clock();
setInterval(clock, 1000);

loadReminders();
renderReminders();
const savedTheme = localStorage.getItem('ultron_theme');
if (savedTheme) setUltronTheme(savedTheme);

updateAIState('MUTED');
connect();

let n = 0, tid = setInterval(() => {
  n += 20;
  $('boot-fill').style.width = `${n}%`;
  $('boot-log').textContent = n < 60 ? 'ASSEMBLING ENERGY RINGS' : n < 100 ? 'SYNCHRONIZING VOICE REACTIVITY' : 'HOLOGRAPHIC COMMAND CORE READY';
  if (n >= 100) {
    clearInterval(tid);
    setTimeout(() => $('boot').classList.add('hidden'), 240);
  }
}, 130);
})();

document.addEventListener("click", event => {
  const target = event.target.closest("[data-action]");
  if (!target) return;
  switch (target.dataset.action) {
    case "openModal-chat": openModal('chat'); break;
    case "openModal-utilities": openModal('utilities'); break;
    case "toggleVoiceListening": toggleVoiceListening(); break;
    case "openModal-reminders": openModal('reminders'); break;
    case "openModal-files": openModal('files'); break;
    case "triggerPowerAction-RESTART": triggerPowerAction('RESTART'); break;
    case "closeModal-chat": closeModal('chat'); break;
    case "sendChatMessage": sendChatMessage(); break;
    case "closeModal-reminders": closeModal('reminders'); break;
    case "addQuickReminder-Tea-Coffee-Break-5": addQuickReminder('Tea / Coffee Break', 5); break;
    case "addQuickReminder-Quick-Meeting-15": addQuickReminder('Quick Meeting', 15); break;
    case "addQuickReminder-Short-Rest-Break-30": addQuickReminder('Short Rest Break', 30); break;
    case "addQuickReminder-Deep-Work-Focus-60": addQuickReminder('Deep Work Focus', 60); break;
    case "saveNewReminder": saveNewReminder(); break;
    case "setRemFilter-all": setRemFilter('all'); break;
    case "setRemFilter-active": setRemFilter('active'); break;
    case "setRemFilter-high": setRemFilter('high'); break;
    case "setRemFilter-done": setRemFilter('done'); break;
    case "closeModal-files": closeModal('files'); break;
    case "uploadSelectedFile": uploadSelectedFile(); break;
    case "closeModal-utilities": closeModal('utilities'); break;
    case "snoozeReminder": snoozeReminder(Number(target.dataset.index), 5); break;
    case "toggleReminderDone": toggleReminderDone(Number(target.dataset.index)); break;
    case "deleteReminder": deleteReminder(Number(target.dataset.index)); break;
  }
});

document.addEventListener("change", event => {
  const target = event.target.closest("[data-action]");
  if (!target) return;
  switch (target.dataset.action) {
    case "setUltronTheme-this-value": setUltronTheme(target.value); break;
  }
});

document.addEventListener("keydown", event => {
  const target = event.target.closest("[data-action]");
  if (!target) return;
  switch (target.dataset.action) {
    case "if-event-key-Enter-sendChatMessage": if(event.key==='Enter')sendChatMessage(); break;
  }
});
