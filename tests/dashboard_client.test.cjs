// Browser protocol smoke tests. No sockets, camera, microphone, external scripts or credentials.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function browser(page, hash = '') {
  const calls = [], sockets = [], elements = new Map(), storage = new Map();
  const element = () => ({
    style: {setProperty() {}}, classList: {add() {}, remove() {}, toggle() {}},
    focus() {}, addEventListener() {}, append() {}, prepend() {}, replaceChildren() {}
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
  const context = {
    document: {getElementById:byId, createElement:element, addEventListener() {}, body:element()},
    location, history:{replaceState() { location.hash = ''; }}, sessionStorage, localStorage:sessionStorage,
    URLSearchParams, URL, CustomEvent:class {}, dispatchEvent() {}, addEventListener() {},
    setInterval() {}, setTimeout() {}, clearInterval() {},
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
  return {calls,sockets,location,storage,context,byId};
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
