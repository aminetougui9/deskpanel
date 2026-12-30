(function () {
  'use strict';
  // Written in plain older JavaScript so it also runs on old phones.
  var svg = window.iconHTML, PREVIEW = location.search === '?preview';
  var MEDIA = [['prev', 'Previous track'], ['play', 'Play or pause'], ['next', 'Next track'],
    ['down', 'Volume down'], ['mute', 'Mute'], ['up', 'Volume up']];
  var $ = function (id) { return document.getElementById(id); };
  var root = document.documentElement;
  var h24 = true, shown = '', toastTimer, key = null, version = 0;

  var IOS = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  if (!IOS) {
    var man = document.createElement('link'); man.rel = 'manifest'; man.href = '/manifest.json'; document.head.appendChild(man);
  }

  // The key arrives after the # in the pairing link, which browsers never send.
  if (location.hash.length > 20) {
    key = location.hash.slice(1);
    // iPhone Home Screen icons get their own empty storage, so there the key stays in the address.
    if (!PREVIEW) {
      try { localStorage.setItem('key', key); } catch (e) {}
      if (!IOS) history.replaceState(null, '', '/');
    }
  } else { try { key = localStorage.getItem('key'); } catch (e) {} }

  function toast(text, stay) {
    clearTimeout(toastTimer); $('toast').textContent = text; $('toast').className = 'show';
    if (!stay) toastTimer = setTimeout(hideToast, 2500);
  }
  function hideToast() { $('toast').className = ''; }
  function call(method, path, body, done) {
    var x = new XMLHttpRequest();
    x.open(method, path); x.timeout = 12000; x.setRequestHeader('X-Panel-Key', key || '');
    x.onload = function () { var d = {}; try { d = JSON.parse(x.responseText); } catch (e) {} done(x.status, d); };
    x.onerror = x.ontimeout = function () { done(0, {}); };
    x.send(body ? JSON.stringify(body) : null);
  }
  function away(on) { document.body.classList[on ? 'add' : 'remove']('away'); }
  function problem(status, d) {
    if (status === 0) { away(true); toast("Can't reach your PC. Is DeskPanel running?", true); }
    else if (status === 401) { away(true); toast('Not paired. Scan the code on your PC again.', true); }
    else toast(d.error || 'That didn\'t work');
  }
  function send(path, body) {
    if (PREVIEW) return;            // the settings page shows a panel that does nothing
    if (navigator.vibrate) navigator.vibrate(12);
    call('POST', path, body, function (s, d) {
      if (s !== 200) return problem(s, d);
      if (path === '/api/media') setTimeout(sound, 450);
    });
  }
  function press(el, fire, repeat) {
    var timer;
    function stop() { clearInterval(timer); el.classList.remove('on'); }
    el.addEventListener('click', function () { if (!el.held) fire(); el.held = false; });
    el.addEventListener('pointerdown', function () {
      el.classList.add('on'); el.held = false;
      if (repeat) timer = setInterval(function () { el.held = true; fire(); }, 220);
    });
    ['pointerup', 'pointerleave', 'pointercancel'].forEach(function (n) { el.addEventListener(n, stop); });
  }
  function two(n) { return (n < 10 ? '0' : '') + n; }
  function hm(d) { var h = d.getHours(); return (h24 ? two(h) : (h % 12 || 12)) + ':' + two(d.getMinutes()); }
  function tick() {
    var d = new Date();
    $('clock').textContent = hm(d);
    $('date').textContent = d.toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' });
    // Nudge everything a few pixels each minute to protect the screen.
    var m = d.getMinutes();
    $('panel').style.transform = 'translate(' + (m % 5 - 2) + 'px,' + (Math.floor(m / 5) % 5 - 2) + 'px)';
  }
  function sky(c) {
    if (c === 0) return 'Clear'; if (c < 3) return 'Partly cloudy'; if (c === 3) return 'Cloudy';
    if (c < 50) return 'Fog'; if (c < 60) return 'Drizzle'; if (c < 70) return 'Rain';
    if (c < 80) return 'Snow'; if (c < 83) return 'Showers'; if (c < 90) return 'Snow showers'; return 'Storm';
  }
  function weather(w) {
    $('weather').textContent = w ? w.temp + '° ' + sky(w.code) : '';
    if (w) { var s = document.createElement('small'); s.textContent = w.high + '° / ' + w.low + '°'; $('weather').appendChild(s); }
  }
  function events(d) {
    var box = $('events'), now = new Date(); box.textContent = '';
    if (d.calendarError) { box.textContent = d.calendarError; return; }
    if (!d.calendarSet) return;
    var left = d.events.filter(function (e) { return e.allDay || new Date(e.end) > now; }).slice(0, 3);
    if (!left.length) { box.textContent = 'Nothing coming up'; return; }
    left.forEach(function (e) {
      var row = document.createElement('div'), t = document.createElement('time'), s = document.createElement('span');
      var p = e.start.slice(0, 10).split('-'), st = e.allDay ? new Date(p[0], p[1] - 1, p[2]) : new Date(e.start);
      var later = st > now && st.toDateString() !== now.toDateString();
      var day = later ? st.toLocaleDateString('en-GB', { weekday: 'short' }) + ' ' : '';
      row.className = 'ev' + (!e.allDay && st <= now ? ' now' : '');
      t.textContent = e.allDay ? (day || 'Today') : day + hm(st); s.textContent = e.title;
      row.appendChild(t); row.appendChild(s); box.appendChild(row);
    });
  }
  function buttons(list) {
    list = list.map(function (b, i) { return { label: b.label, icon: b.icon, id: i }; });
    var sig = JSON.stringify(list); if (sig === shown) return; shown = sig;
    $('buttons').textContent = '';
    list.forEach(function (b) {
      var el = document.createElement('button'), s = document.createElement('span');
      el.type = 'button'; el.innerHTML = svg(b.icon); s.textContent = b.label; el.appendChild(s);
      press(el, function () { send('/api/button', { id: b.id, label: b.label }); });
      $('buttons').appendChild(el);
    });
  }
  // Template and background picture
  var last = null, draft = null, photo = '', asked = '';
  function look(d) {
    var c = document.body.classList, t = 't-' + d.template;
    if (!c.contains(t)) {
      Array.prototype.slice.call(c).forEach(function (n) { if (n.slice(0, 2) === 't-') c.remove(n); });
      c.add(t);
    }
    root.style.setProperty('--dim', (d.dim === undefined ? 40 : d.dim) / 100);
    if (d.template !== 'photo') { $('photo').style.backgroundImage = ''; photo = asked = ''; return; }
    if (!d.background || d.background === asked) return;
    asked = d.background;
    var x = new XMLHttpRequest();
    x.open('GET', '/api/background'); x.responseType = 'blob'; x.setRequestHeader('X-Panel-Key', key || '');
    x.onload = function () {
      if (x.status !== 200) { asked = ''; return; }
      if (photo) URL.revokeObjectURL(photo);
      photo = URL.createObjectURL(x.response); $('photo').style.backgroundImage = 'url(' + photo + ')';
    };
    x.onerror = function () { asked = ''; };
    x.send();
  }
  function show() {
    if (!last) return;
    var d = {}, k;
    for (k in last) d[k] = last[k];
    if (draft) for (k in draft) d[k] = draft[k];
    $('gear').hidden = PREVIEW || !d.canEdit;
    h24 = d.clock24h; look(d); tick(); weather(d.weather); events(d); buttons(d.buttons);
  }
  if (PREVIEW) window.showDraft = function (d) { draft = d; show(); };
  function refresh() {
    call('GET', '/api/panel', null, function (s, d) {
      if (s !== 200) return problem(s, d);
      if (document.body.classList.contains('away')) { away(false); hideToast(); }
      if (version && d.version !== version) return location.reload();
      version = d.version;
      last = d; show();
    });
  }
  // Song title and volume slider
  var slider = $('slider'), touched = 0, sending = false, wanted = null, icon = '';
  function level(n) { slider.value = n; slider.style.setProperty('--at', n + '%'); $('level').textContent = n + '%'; }
  function flush() {
    if (sending || wanted === null) return;
    var n = wanted; wanted = null; sending = true;
    call('POST', '/api/volume', { level: n }, function (s, d) {
      sending = false; if (s !== 200) { wanted = null; return problem(s, d); } flush();
    });
  }
  slider.addEventListener('input', function () {
    touched = Date.now(); wanted = +slider.value; level(wanted);
    if (wanted) document.body.classList.remove('muted');
    flush();
  });
  function sound() {
    if (document.hidden) return;
    call('GET', '/api/sound', null, function (s, d) {
      if (s !== 200) return;          // refresh() reports connection problems
      var c = document.body.classList, v = d.volume, g = d.song;
      $('song').querySelector('b').textContent = g ? g.title : '';
      $('song').querySelector('span').textContent = g ? g.artist : 'Nothing playing';
      var want = !g ? 'play' : g.playing ? 'pause' : 'start';
      if (want !== icon) { icon = want; document.querySelector('.play').innerHTML = svg(want); }
      c[v ? 'add' : 'remove']('hasvol');
      if (v && Date.now() - touched > 1500) { level(v.level); c[v.muted ? 'add' : 'remove']('muted'); }
    });
  }
  MEDIA.forEach(function (m) {
    var el = document.createElement('button');
    el.type = 'button'; el.className = m[0]; el.innerHTML = svg(m[0]); el.setAttribute('aria-label', m[1]);
    press(el, function () { send('/api/media', { action: m[0] }); }, m[0] === 'up' || m[0] === 'down');
    $('media').appendChild(el);
  });
  function full() {
    var can = !PREVIEW && root.requestFullscreen && !document.fullscreenElement;
    document.body.classList[can ? 'add' : 'remove']('canfull');
  }
  $('full').onclick = function () { root.requestFullscreen().catch(function () {}); };
  document.addEventListener('fullscreenchange', full);
  document.addEventListener('contextmenu', function (e) { e.preventDefault(); });
  document.addEventListener('visibilitychange', function () { if (!document.hidden) { refresh(); sound(); } });
  $('gear').innerHTML = svg('gear');
  $('gear').onclick = function () { location.href = IOS ? '/edit#' + key : '/edit'; };
  full(); tick(); refresh(); setInterval(tick, 1000); setInterval(refresh, 10000);
  sound(); setInterval(sound, 2000);
})();
