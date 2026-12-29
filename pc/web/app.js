(function () {
  'use strict';
  // Written in plain older JavaScript so it also runs on old phones.
  var P = {
    globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c5 5 5 13 0 18M12 3c-5 5-5 13 0 18"/>',
    chat: '<path d="M4 5h16v11H10l-5 4v-4H4z"/>', folder: '<path d="M3 6h6l2 2h10v11H3z"/>',
    music: '<circle cx="7" cy="18" r="3"/><circle cx="17" cy="16" r="3"/><path d="M10 18V6l10-2v12"/>',
    note: '<path d="M6 3h12v18H6zM9 8h6M9 12h6M9 16h3"/>',
    calc: '<path d="M5 3h14v18H5zM8 7h8M8 12h.01M12 12h.01M16 12h.01M8 16h.01M12 16h.01M16 16h.01"/>',
    crop: '<path d="M7 2v15h15M2 7h15v15"/>', desktop: '<path d="M3 4h18v12H3zM8 20h8M12 16v4"/>',
    windows: '<path d="M3 7h12v10H3zM8 7V4h13v10h-6"/>',
    sliders: '<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',
    moon: '<path d="M20 14A8 8 0 1 1 10 4a7 7 0 0 0 10 10z"/>',
    lock: '<path d="M5 11h14v10H5zM8 11V7a4 4 0 0 1 8 0v4"/>', app: '<path d="M4 4h16v16H4zM4 9h16"/>',
    prev: '<path d="M19 5L9 12l10 7zM5 5v14"/>', next: '<path d="M5 5l10 7-10 7zM19 5v14"/>',
    play: '<path d="M3 5l9 7-9 7zM16 5v14M20 5v14"/>',
    start: '<path d="M7 4l13 8-13 8z"/>', pause: '<path d="M8 5v14M16 5v14"/>',
    down: '<path d="M4 9h4l5-4v14l-5-4H4zM17 12h5"/>', up: '<path d="M4 9h4l5-4v14l-5-4H4zM17 12h5M19.500 9.500v5"/>',
    mute: '<path d="M4 9h4l5-4v14l-5-4H4zM17 10l5 5M22 10l-5 5"/>'
  };
  var MEDIA = [['prev', 'Previous track'], ['play', 'Play or pause'], ['next', 'Next track'],
    ['down', 'Volume down'], ['mute', 'Mute'], ['up', 'Volume up']];
  var $ = function (id) { return document.getElementById(id); };
  var h24 = true, shown = '', toastTimer, key = null, version = 0;

  // The key arrives after the # in the pairing link, which browsers never send.
  if (location.hash.length > 20) {
    key = location.hash.slice(1);
    try { localStorage.setItem('key', key); } catch (e) {}
    history.replaceState(null, '', '/');
  } else { try { key = localStorage.getItem('key'); } catch (e) {} }

  function svg(name) { return '<svg viewBox="0 0 24 24" aria-hidden="true">' + (P[name] || P.app) + '</svg>'; }
  function toast(text, stay) {
    clearTimeout(toastTimer); $('toast').textContent = text; $('toast').className = 'show';
    if (!stay) toastTimer = setTimeout(hideToast, 2500);
  }
  function hideToast() { $('toast').className = ''; }
  function call(method, path, body, done) {
    var x = new XMLHttpRequest();
    x.open(method, path); x.timeout = 6000; x.setRequestHeader('X-Panel-Key', key || '');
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
    var sig = JSON.stringify(list); if (sig === shown) return; shown = sig;
    $('buttons').textContent = '';
    list.forEach(function (b) {
      var el = document.createElement('button'), s = document.createElement('span');
      el.type = 'button'; el.innerHTML = svg(b.icon); s.textContent = b.label; el.appendChild(s);
      press(el, function () { send('/api/button', { id: b.id, label: b.label }); });
      $('buttons').appendChild(el);
    });
  }
  function refresh() {
    call('GET', '/api/panel', null, function (s, d) {
      if (s !== 200) return problem(s, d);
      if (document.body.classList.contains('away')) { away(false); hideToast(); }
      if (version && d.version !== version) return location.reload();
      version = d.version;
      h24 = d.clock24h; tick(); weather(d.weather); events(d); buttons(d.buttons);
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
      $('song').firstChild.textContent = g ? g.title : '';
      $('song').lastChild.textContent = g ? g.artist : 'Nothing playing';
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
  var root = document.documentElement;
  function full() {
    var can = root.requestFullscreen && !document.fullscreenElement;
    document.body.classList[can ? 'add' : 'remove']('canfull');
  }
  $('full').onclick = function () { root.requestFullscreen().catch(function () {}); };
  document.addEventListener('fullscreenchange', full);
  document.addEventListener('contextmenu', function (e) { e.preventDefault(); });
  document.addEventListener('visibilitychange', function () { if (!document.hidden) { refresh(); sound(); } });
  full(); tick(); refresh(); setInterval(tick, 1000); setInterval(refresh, 10000);
  sound(); setInterval(sound, 2000);
})();
