// Browser protocol smoke tests. No sockets, camera, microphone, external scripts or credentials.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function browser(page, hash = '', savedReminders) {
  const calls = [], sockets = [], elements = new Map(), storage = new Map();
  const intervals = new Map();
  const element = () => ({
    style: {setProperty() {}}, classList: {add() {}, remove() {}, toggle() {}},
    focus() {}, addEventListener() {}, append() {}, prepend() {}, replaceChildren() {},
    cloneNode() { return element(); }
  });
  const byId = id => {
    if (!elements.has(id)) elements.set(id, element());
    return elements.get(id);
  };
  const location = {hash, pathname:'/', protocol:'https:', host:'192.168.8.2:8000',
    replace(url) { this.next = url; }};
  const sessionStorage = {
    getItem: key => storage.get(key), setItem: (k, v) => storage.set(k, v),
    removeItem: key => storage.delete(key)
  };
  if (page === 'app') storage.set('ultron_proof', 'dummy-proof');
  if (savedReminders !== undefined) storage.set('ultron_reminders', savedReminders);
  const context = {
    document: {getElementById:byId, createElement:element, addEventListener() {}, body:element()},
    location, history:{replaceState() { location.hash = ''; }}, sessionStorage, localStorage:sessionStorage,
    URLSearchParams, URL, CustomEvent:class {}, dispatchEvent() {}, addEventListener() {},
    setInterval(fn, delay) { intervals.set(delay, fn); }, setTimeout() {}, clearInterval() {},
    WebSocket: class { constructor(url, protocols) { sockets.push({url, protocols:[...protocols]}); } },
    fetch: async (url, options) => {
      calls.push({url,options});
      return {ok:true, status:200, json:async () => ({ok:true,proof:'fixture-proof',files:[]})};
    },
  };
  context.window = context;
  const html = fs.readFileSync(path.join(__dirname, '../dashboard/static', page+'.html'), 'utf8');
  assert.ok(html.includes('src="'+page+'.js"'));
  vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../dashboard/static',page+'.js'),'utf8'),context);
  return {calls,sockets,location,storage,context,byId,intervals};
}

test('QR bootstrap exchanges the fragment and reconnects with origin-bound proof', async () => {
  const b = browser('login','#pair=123456');
  await new Promise(setImmediate);
  assert.equal(b.location.hash,'');
  assert.equal(b.calls[0].url,'/login');
  assert.deepEqual(JSON.parse(b.calls[0].options.body),{pin:'123456'});
  assert.equal(b.storage.get('ultron_proof'),'fixture-proof');
  assert.equal(b.location.next,'/');
});

test('paired client authenticates HTTP and WebSocket without credential URLs', async () => {
  const b = browser('app');
  await new Promise(setImmediate);
  assert.equal(b.calls[0].options.headers['X-Ultron-Session'],'dummy-proof');
  assert.deepEqual(b.sockets,[{url:'wss://192.168.8.2:8000/ws',protocols:['ultron-v1','dummy-proof']}]);
  await b.context.sendBackendCommand('synthetic command');
  assert.deepEqual(JSON.parse(b.calls.at(-1).options.body),{text:'synthetic command'});
  b.byId('file-upload-input').files = [{name:'fixture.txt'}];
  await b.context.uploadSelectedFile();
  const upload = b.calls.find(req => req.url === '/api/upload');
  assert.equal(upload.options.headers['X-Filename'],'fixture.txt');
  assert.equal(upload.options.headers['X-Ultron-Session'],'dummy-proof');
});

test('paired workflow progress renders separately from voice and private content', () => {
  const b = browser('app');
  const progress = {type:'workflow', state:'paused', finished:2, total:4, text:'private'};
  const oldVoice = b.byId('voice-readout').textContent;
  b.context.receiveTelemetry(progress);
  assert.equal(b.byId('workflow-readout').textContent, 'Paused · 2/4');
  assert.equal(b.byId('workflow-label').hidden, false);
  assert.equal(b.byId('voice-readout').textContent, oldVoice);
  for (const invalid of [{state:'unknown'}, {state:'__proto__'}, {total:13}, {finished:-1}, {total:'4'}]) {
    b.context.receiveTelemetry({...progress, ...invalid});
    assert.equal(b.byId('workflow-readout').textContent, 'Paused · 2/4');
  }
});

test('upload failures convey actionable messages even for empty or non-JSON bodies', async () => {
  const b = browser('app');
  await new Promise(setImmediate);
  b.byId('file-upload-input').files = [{name:'test.txt'}];
  const messages = [];
  b.context.showToast = (_, msg) => messages.push(msg);
  for (const status of [403,409,413,422,429]) {
    b.context.fetch = async () => ({ok:false,status, json:async () => {throw Error('bad JSON');}});
    await b.context.uploadSelectedFile();
  }
  assert.deepEqual(messages,['Transfer denied.','Filename conflict or workspace full.','File exceeds 2 MiB.','Unsupported filename.','Transfer limit reached. Try later.']);
});

test('corrupt reminder data preserves the original value and allows dashboard reconnect', async () => {
  for (const saved of ['broken JSON', 'null', '[null]']) {
    const b = browser('app', '', saved);
    await new Promise(setImmediate);
    assert.equal(b.sockets.length, 1);
    const messages = [];
    b.context.showToast = (_, message) => messages.push(message);
    b.context.addQuickReminder('Fixture', 5);
    assert.equal(b.storage.get('ultron_reminders'), saved);
    assert.match(messages[0], /existing data was preserved/i);
  }
});

test('legacy reminders that share an ID act on the selected row', () => {
  const first = {id: 1, title: 'First fixture', time: '2030-01-01T12:00', done: false};
  const second = {...first, title: 'Second fixture'};
  const b = browser('app', '', JSON.stringify([first, second]));
  const rows = b.byId('reminders-list-box').innerHTML;
  assert.match(rows, /Second fixture[\s\S]*data-action="toggleReminderDone" data-index="1"/);
  b.context.toggleReminderDone(1);
  assert.deepEqual(JSON.parse(b.storage.get('ultron_reminders')), [first, {...second, done: true}]);
  b.context.deleteReminder(1);
  b.context.deleteReminder(0);
  assert.equal(b.byId('reminders-badge').textContent, 'Reminders');
});

test('a due reminder is persisted as complete before alerting and survives reload', () => {
  const due = {id: 1, title: 'Due fixture', time: '2020-01-01T12:00', done: false};
  const b = browser('app', '', JSON.stringify([due]));
  const alerts = [];
  b.context.showToast = (_, message) => {
    assert.equal(JSON.parse(b.storage.get('ultron_reminders'))[0].done, true);
    alerts.push(message);
  };
  b.intervals.get(4000)();
  b.intervals.get(4000)();
  assert.deepEqual(alerts, [due.title]);
  const reopened = browser('app', '', b.storage.get('ultron_reminders'));
  reopened.context.showToast = (_, message) => alerts.push(message);
  reopened.intervals.get(4000)();
  assert.deepEqual(alerts, [due.title]);
});
