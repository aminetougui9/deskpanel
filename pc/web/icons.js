(function () {
  'use strict';
  var P = {
    // More icons for shortcuts. To add one, draw it on a 24 by 24 grid.
    video: '<path d="M3 5h18v14H3zM10 9l5 3-5 3z"/>', mail: '<path d="M3 5h18v14H3zM3 6l9 7 9-7"/>',
    game: '<path d="M7 7h10a5 5 0 0 1 5 5v5l-4-2H6l-4 2v-5a5 5 0 0 1 5-5zM8 10v3M6.500 11.500h3M15 12h.01M18 11h.01"/>',
    code: '<path d="M8 6l-6 6 6 6M16 6l6 6-6 6"/>', book: '<path d="M12 6c-3-2-6-2-9-1v14c3-1 6-1 9 1 3-2 6-2 9-1V5c-3-1-6-1-9 1zM12 6v14"/>',
    work: '<path d="M3 8h18v12H3zM9 8V4h6v4M3 13h18"/>', star: '<path d="M12 3l3 6 6 1-4.500 4.500 1 6.500-5.500-3-5.500 3 1-6.500L3 10l6-1z"/>',
    home: '<path d="M3 11l9-8 9 8M6 9v11h12V9M10 20v-6h4v6"/>', camera: '<path d="M3 7h5l2-3h4l2 3h5v13H3z"/><circle cx="12" cy="13" r="4"/>',
    cart: '<path d="M2 4h3l3 11h10l3-8H6"/><circle cx="9" cy="19" r="1.500"/><circle cx="17" cy="19" r="1.500"/>',
    mic: '<path d="M9 5a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0zM5 11a7 7 0 0 0 14 0M12 18v3"/>', phone: '<path d="M7 2h10v20H7zM11 18h2"/>',
    gear: '<circle cx="12" cy="12" r="3.500"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4M5 5l2.800 2.800M16.200 16.200L19 19M19 5l-2.800 2.800M7.800 16.200L5 19"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l4 2"/>', power: '<path d="M12 3v9M7 6a8 8 0 1 0 10 0"/>',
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
  window.ICON_NAMES = ['app', 'globe', 'chat', 'mail', 'folder', 'note', 'book', 'work', 'code', 'calc', 'music', 'video',
    'camera', 'mic', 'game', 'cart', 'home', 'star', 'phone', 'clock', 'crop', 'desktop', 'windows', 'sliders', 'moon', 'lock', 'power'];
  // An icon is a name from the list above, or an emoji.
  window.iconHTML = function (name) {
    if (!P[name] && /^[^\x00-\x7f]{1,12}$/.test(name || '')) return '<i class="emoji">' + name + '</i>';
    return '<svg viewBox="0 0 24 24" aria-hidden="true">' + (P[name] || P.app) + '</svg>';
  };
})();
