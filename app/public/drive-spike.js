'use strict';
var CLIENT_ID = '649540462469-jja9onkioqa2cqa9qk4omqvpetltdve5.apps.googleusercontent.com';
var SCOPE = 'https://www.googleapis.com/auth/drive.appdata';
var API = 'https://www.googleapis.com/drive/v3/';
var UPLOAD = 'https://www.googleapis.com/upload/drive/v3/files';
var token = null;
var client = null;
var lines = [];
var listEl = document.getElementById('results');

function log(msg) {
  var line = new Date().toISOString() + ' ' + msg;
  lines.push(line);
  var li = document.createElement('li');
  li.textContent = line;
  listEl.appendChild(li);
}
function yn(b) { return b ? 'yes' : 'no'; }
function need() {
  if (!token) { log('No token. Press Sign in first.'); return false; }
  return true;
}
function api(method, url, body, headers) {
  var h = { Authorization: 'Bearer ' + token };
  for (var k in (headers || {})) h[k] = headers[k];
  return fetch(url, { method: method, headers: h, body: body });
}
function fail(label) {
  return function (e) { log(label + ' failed: ' + (e && e.message ? e.message : String(e))); };
}

function leakChecks(t) {
  var inStore = function (s) {
    try {
      for (var i = 0; i < s.length; i++) {
        var k = s.key(i);
        if (k.indexOf(t) !== -1 || String(s.getItem(k)).indexOf(t) !== -1) return true;
      }
    } catch (e) { return 'unreadable'; }
    return false;
  };
  log('token in location.href: ' + yn(location.href.indexOf(t) !== -1));
  log('token in location.hash: ' + yn(location.hash.indexOf(t) !== -1));
  log('token in document.referrer: ' + yn(document.referrer.indexOf(t) !== -1));
  log('token in localStorage: ' + inStore(localStorage));
  log('token in sessionStorage: ' + inStore(sessionStorage));
}

function ensureClient() {
  if (client) return true;
  if (!(window.google && google.accounts && google.accounts.oauth2)) {
    log('Google script not loaded. Press Load Google script first.');
    return false;
  }
  client = google.accounts.oauth2.initTokenClient({
    client_id: CLIENT_ID,
    scope: SCOPE,
    callback: function () {},
    error_callback: function () {}
  });
  return true;
}

function signIn(label, prompt, full) {
  if (!ensureClient()) return;
  var start = performance.now();
  log(label + ': requesting (prompt=' + JSON.stringify(prompt) + ')');
  client.callback = function (r) {
    var ms = Math.round(performance.now() - start);
    log(label + ': callback after ' + ms + ' ms');
    if (r.error) {
      log(label + ': error type: ' + r.error + (r.error_description ? ' / ' + r.error_description : ''));
      return;
    }
    token = r.access_token;
    log(label + ': success');
    if (full) {
      log('expires_in: ' + r.expires_in);
      log('granted scope: ' + r.scope);
      log('hasGrantedAllScopes: ' + google.accounts.oauth2.hasGrantedAllScopes(r, SCOPE));
      leakChecks(token);
    }
  };
  client.error_callback = function (e) {
    log(label + ': error_callback after ' + Math.round(performance.now() - start) + ' ms, type: ' + (e && e.type));
  };
  try { client.requestAccessToken({ prompt: prompt }); } catch (e) { fail(label)(e); }
}

document.getElementById('b-load').addEventListener('click', function () {
  if (window.google && google.accounts) { log('Google script already loaded.'); return; }
  var s = document.createElement('script');
  s.src = 'https://accounts.google.com/gsi/client';
  s.onload = function () { log('Google script loaded.'); };
  s.onerror = function () { log('Google script failed to load.'); };
  document.head.appendChild(s);
});
document.getElementById('b-signin').addEventListener('click', function () { signIn('Sign in', '', true); });
document.getElementById('b-again').addEventListener('click', function () {
  log('Note whether a popup showed (even briefly).');
  signIn('Sign in again', '', false);
});
document.getElementById('b-chooser').addEventListener('click', function () {
  log('Check that the account chooser shows.');
  signIn('Account chooser', 'select_account', false);
});

var lastId = null, lastBody = null;
function multipart(id, json) {
  var b = 'vocalotlspike' + Date.now();
  var meta = JSON.stringify({ id: id, name: 'spike-test.json', parents: ['appDataFolder'] });
  var body = '--' + b + '\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n' + meta +
    '\r\n--' + b + '\r\nContent-Type: application/json\r\n\r\n' + json + '\r\n--' + b + '--';
  return { body: body, type: 'multipart/related; boundary=' + b };
}
document.getElementById('b-write').addEventListener('click', function () {
  if (!need()) return;
  api('GET', API + 'files/generateIds?count=1&space=appDataFolder').then(function (r) {
    log('generateIds: HTTP ' + r.status);
    return r.json();
  }).then(function (j) {
    var id = j.ids && j.ids[0];
    if (!id) { log('no id returned'); return; }
    lastId = id;
    var obj = { test: true, t: Date.now() };
    var json = JSON.stringify(obj);
    lastBody = json;
    var m = multipart(id, json);
    return api('POST', UPLOAD + '?uploadType=multipart&fields=id,size', m.body, { 'Content-Type': m.type }).then(function (r) {
      log('create: HTTP ' + r.status + ', body bytes ' + json.length);
      return api('POST', UPLOAD + '?uploadType=multipart&fields=id,size', m.body, { 'Content-Type': m.type });
    }).then(function (r) {
      log('retry same create: HTTP ' + r.status + ' (expect 409)');
      return api('GET', API + 'files/' + id + '?alt=media');
    }).then(function (r) {
      log('read back: HTTP ' + r.status);
      return r.text();
    }).then(function (t) {
      log('read back matches: ' + yn(t === lastBody));
    });
  }).catch(fail('Write test file'));
});

function listFiles() {
  return api('GET', API + 'files?spaces=appDataFolder&fields=' + encodeURIComponent('files(id,name,size)')).then(function (r) {
    var status = r.status;
    return r.json().then(function (j) { return { status: status, files: j.files || [] }; });
  });
}
document.getElementById('b-list').addEventListener('click', function () {
  if (!need()) return;
  listFiles().then(function (x) {
    log('list: HTTP ' + x.status + ', count ' + x.files.length);
  }).catch(fail('List'));
});

document.getElementById('b-email').addEventListener('click', function () {
  if (!need()) return;
  api('GET', API + 'about?fields=' + encodeURIComponent('user(emailAddress,displayName)')).then(function (r) {
    var status = r.status;
    return r.json().then(function (j) {
      var e = j.user && j.user.emailAddress;
      log('about: HTTP ' + status + ', email returned: ' + yn(!!e) + (e ? ', domain: ' + e.split('@').pop() : ''));
    });
  }).catch(fail('Account email'));
});

document.getElementById('b-clean').addEventListener('click', function () {
  if (!need()) return;
  var t = token;
  listFiles().then(function (x) {
    log('list before delete: HTTP ' + x.status + ', count ' + x.files.length);
    return x.files.reduce(function (p, f) {
      return p.then(function () {
        return api('DELETE', API + 'files/' + f.id).then(function (r) { log('delete file: HTTP ' + r.status); });
      });
    }, Promise.resolve());
  }).then(listFiles).then(function (x) {
    log('list after delete: HTTP ' + x.status + ', count ' + x.files.length + ' (expect 0)');
    return new Promise(function (resolve) {
      var done = false;
      var timer = setTimeout(function () { if (!done) { done = true; log('revoke: no callback in 10 s'); resolve(); } }, 10000);
      google.accounts.oauth2.revoke(t, function (d) {
        if (done) return;
        done = true; clearTimeout(timer);
        log('revoke: successful=' + d.successful + (d.error ? ', error=' + d.error : ''));
        resolve();
      });
    });
  }).catch(fail('Delete and revoke')).then(function () {
    token = null; t = null;
    log('token variable dropped.');
  });
});

document.getElementById('b-copy').addEventListener('click', function () {
  var text = lines.join('\n');
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(function () { log('Copied ' + lines.length + ' lines.'); },
      function () { log('Copy failed. Select the list and copy by hand.'); });
  } else {
    log('Clipboard not available. Select the list and copy by hand.');
  }
});

log('Page ready. top-level window: ' + yn(window.top === window.self));
