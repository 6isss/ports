/* 6is69 Ports — renders the catalog from ports.json (PortMaster V3 format). */
(function () {
  'use strict';

  var PLACEHOLDER_OWNER = 'YOUR_GITHUB_USER';

  var grid = document.getElementById('ports-grid');
  var statusBox = document.getElementById('catalog-status');
  var countBox = document.getElementById('port-count');
  var searchInput = document.getElementById('search');
  var notice = document.getElementById('placeholder-notice');

  var cards = []; // { el, haystack }

  // ---- helpers ---------------------------------------------------------

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (key) {
        var value = attrs[key];
        if (value === null || value === undefined || value === false) return;
        if (key === 'class') node.className = value;
        else if (key === 'text') node.textContent = value;
        else if (key.indexOf('on') === 0) node.addEventListener(key.slice(2), value);
        else node.setAttribute(key, value === true ? '' : String(value));
      });
    }
    (children || []).forEach(function (child) {
      if (child === null || child === undefined) return;
      node.appendChild(typeof child === 'string' ? document.createTextNode(child) : child);
    });
    return node;
  }

  function formatBytes(bytes) {
    if (typeof bytes !== 'number' || !isFinite(bytes)) return '';
    if (bytes >= 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(bytes >= 100 * 1024 * 1024 ? 0 : 1) + ' MB';
    if (bytes >= 1024) return Math.round(bytes / 1024) + ' KB';
    return bytes + ' B';
  }

  function formatDate(iso) {
    if (!iso) return '';
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
    if (!m) return iso;
    var d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
    try {
      return d.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' });
    } catch (e) {
      return iso;
    }
  }

  function portId(entry) {
    return String(entry.name || '').replace(/\.zip$/i, '');
  }

  function imageUrl(id, image) {
    if (!image || !image.screenshot) return null;
    return 'screenshots/' + id + '.' + image.screenshot;
  }

  function availabilityLabel(value) {
    switch (String(value || '').toLowerCase()) {
      case 'full': return 'Ready to run';
      case 'free': return 'Free · needs your files';
      case 'demo': return 'Demo · needs your files';
      case 'paid': return 'Paid game · needs your files';
      default: return value || '';
    }
  }

  // ---- rendering -------------------------------------------------------

  function buildMedia(entry, id) {
    var attr = entry.attr || {};
    var image = attr.image || {};
    var src = imageUrl(id, image);
    var media = el('div', { class: 'card-media' });

    if (src) {
      var img = el('img', {
        src: src,
        alt: attr.title + ' screenshot',
        loading: 'lazy',
        decoding: 'async'
      });
      img.addEventListener('error', function () {
        img.remove();
        media.insertBefore(buildPlaceholder(attr.title), media.firstChild);
      });
      media.appendChild(img);
    } else {
      media.appendChild(buildPlaceholder(attr.title));
    }

    var badges = el('div', { class: 'badges' });
    if (attr.availability) {
      badges.appendChild(el('span', {
        class: 'badge avail-' + String(attr.availability).toLowerCase(),
        text: availabilityLabel(attr.availability)
      }));
    }
    (attr.genres || []).forEach(function (g) {
      badges.appendChild(el('span', { class: 'badge', text: g }));
    });
    media.appendChild(badges);
    return media;
  }

  function buildPlaceholder(title) {
    var text = String(title || '?').trim();
    var mono = text.charAt(0).toUpperCase() || '?';
    return el('div', { class: 'placeholder', 'aria-hidden': 'true' }, [
      el('div', null, [
        el('span', { class: 'mono', text: mono }),
        el('span', { class: 'cap', text: 'No screenshot yet' })
      ])
    ]);
  }

  function buildTags(attr) {
    var tags = [];
    (attr.runtime || []).forEach(function (rt) {
      tags.push(el('span', { class: 'tag runtime', title: 'Installed by PortMaster (official runtime)', text: rt.replace(/\.squashfs$/, '') }));
    });
    if (attr.rtr) tags.push(el('span', { class: 'tag', text: 'Ready to run' }));
    (attr.arch || []).forEach(function (a) {
      tags.push(el('span', { class: 'tag', text: a }));
    });
    (attr.reqs || []).forEach(function (r) {
      tags.push(el('span', { class: 'tag', text: r }));
    });
    if (!tags.length) return null;
    return el('div', { class: 'tags' }, tags);
  }

  function buildStores(attr) {
    var stores = (attr.store || []).filter(function (s) { return s && s.gameurl; });
    if (!stores.length) return null;
    var label = attr.availability === 'paid' || attr.availability === 'demo' ? 'Get the game:' : 'Official page:';
    var row = el('div', { class: 'stores' }, [el('span', { class: 'muted', text: label })]);
    stores.forEach(function (s) {
      row.appendChild(el('a', {
        href: s.gameurl,
        target: '_blank',
        rel: 'noopener noreferrer',
        title: s.developerurl ? 'Developer: ' + s.developerurl : null,
        text: (s.name || 'Store') + ' ↗'
      }));
    });
    return row;
  }

  function buildDetails(entry, id) {
    var attr = entry.attr || {};
    var source = entry.source || {};
    var rows = [];
    function row(label, value) {
      if (value === null || value === undefined || value === '') return;
      rows.push(el('dt', { text: label }));
      rows.push(el('dd', null, typeof value === 'string' ? [value] : [value]));
    }

    var files = (entry.items || []).slice();
    if (entry.items_opt && entry.items_opt.length) files = files.concat(entry.items_opt);
    if (files.length) {
      rows.push(el('dt', { text: 'Installs' }));
      var dd = el('dd');
      files.forEach(function (item, i) {
        if (i) dd.appendChild(document.createTextNode(', '));
        dd.appendChild(el('code', { text: item }));
      });
      rows.push(dd);
    }
    row('Port id', el('code', { text: id }));
    row('Download', el('code', { text: entry.name }));
    row('MD5', el('code', { text: source.md5 || '' }));
    row('Runtime', (attr.runtime && attr.runtime.length)
      ? attr.runtime.join(', ') + ' (official PortMaster runtime)'
      : 'None needed');
    row('Architecture', (attr.arch && attr.arch.length) ? attr.arch.join(', ') : 'Any');
    row('Availability', availabilityLabel(attr.availability));
    row('Added', formatDate(source.date_added));
    row('Updated', formatDate(source.date_updated));

    return el('details', { class: 'card-details' }, [
      el('summary', { text: 'Package details' }),
      el('dl', null, rows)
    ]);
  }

  function buildCard(entry) {
    var attr = entry.attr || {};
    var source = entry.source || {};
    var id = portId(entry);

    var title = attr.title || id;
    var porters = (attr.porter || []).filter(Boolean);

    var body = el('div', { class: 'card-body' }, [
      el('h3', { class: 'card-title', text: title }),
      porters.length ? el('p', { class: 'byline' }, ['Port by ', el('strong', { text: porters.join(', ') })]) : null,
      attr.desc ? el('p', { class: 'card-desc', text: attr.desc }) : null,
      buildTags(attr),
      attr.inst ? el('p', { class: 'inst' }, [
        el('span', { class: 'inst-label', text: 'Before you play' }),
        attr.inst
      ]) : null,
      buildStores(attr),
      el('div', { class: 'card-meta' }, [
        el('span', { text: formatBytes(source.size) }),
        source.date_updated ? el('span', { text: 'Updated ' + formatDate(source.date_updated) }) : null,
        entry.version ? el('span', { text: 'Catalog v' + entry.version }) : null
      ]),
      buildDetails(entry, id),
      el('div', { class: 'card-foot' }, [
        el('a', {
          class: 'btn btn-download',
          href: source.url || '#',
          download: entry.name || null,
          rel: 'noopener',
          'aria-label': 'Download ' + (entry.name || title)
        }, [
          el('span', { text: 'Download ' + (entry.name || title) }),
          el('span', { class: 'dl-size', text: formatBytes(source.size) })
        ])
      ])
    ]);

    var card = el('article', { class: 'card', 'data-port': id }, [
      buildMedia(entry, id),
      body
    ]);

    var haystack = [
      title, attr.desc || '', porters.join(' '), (attr.genres || []).join(' '), id, entry.name || ''
    ].join(' ').toLowerCase();

    return { el: card, haystack: haystack };
  }

  function applyFilter() {
    var query = (searchInput.value || '').trim().toLowerCase();
    var shown = 0;
    cards.forEach(function (card) {
      var match = !query || query.split(/\s+/).every(function (term) { return card.haystack.indexOf(term) !== -1; });
      card.el.hidden = !match;
      if (match) shown += 1;
    });
    var total = cards.length;
    countBox.textContent = total === 0
      ? 'No ports in the catalog yet.'
      : (query
        ? shown + ' of ' + total + (total === 1 ? ' port' : ' ports') + ' matching “' + query + '”'
        : total + (total === 1 ? ' port' : ' ports') + ' available');
    if (total > 0 && shown === 0) {
      statusBox.hidden = false;
      statusBox.className = 'status';
      statusBox.textContent = 'No port matches your search. Try a different word.';
    } else if (total > 0) {
      statusBox.hidden = true;
    }
  }

  function showError(message) {
    statusBox.hidden = false;
    statusBox.className = 'status error';
    statusBox.textContent = '';
    statusBox.appendChild(document.createTextNode(message));
  }

  // ---- load ------------------------------------------------------------

  async function load() {
    var res;
    try {
      res = await fetch('ports.json', { cache: 'no-cache' });
    } catch (err) {
      showError(
        'Could not load ports.json (' + err.message + '). If you opened index.html directly from disk, ' +
        'serve the folder instead: python3 -m http.server 8000'
      );
      countBox.textContent = 'Catalog unavailable';
      return;
    }
    if (!res.ok) {
      showError('Could not load ports.json (HTTP ' + res.status + ').');
      countBox.textContent = 'Catalog unavailable';
      return;
    }

    var data;
    try {
      data = await res.json();
    } catch (err) {
      showError('ports.json is not valid JSON: ' + err.message);
      countBox.textContent = 'Catalog unavailable';
      return;
    }

    var portsMap = (data && data.ports) || {};
    var entries = Object.keys(portsMap).map(function (key) {
      var entry = Object.assign({}, portsMap[key]);
      if (!entry.name) entry.name = key;
      return entry;
    });

    entries.sort(function (a, b) {
      var ta = String((a.attr && a.attr.title) || a.name).toLowerCase();
      var tb = String((b.attr && b.attr.title) || b.name).toLowerCase();
      return ta.localeCompare(tb);
    });

    grid.textContent = '';
    cards = entries.map(function (entry) {
      var card = buildCard(entry);
      grid.appendChild(card.el);
      return card;
    });

    statusBox.hidden = true;
    statusBox.className = 'status';

    // Warn if the generated URLs still carry the placeholder GitHub owner.
    if (notice) {
      var hasPlaceholder = entries.some(function (e) {
        return e.source && typeof e.source.url === 'string' && e.source.url.indexOf(PLACEHOLDER_OWNER) !== -1;
      });
      notice.hidden = !hasPlaceholder;
    }

    if (!entries.length) {
      statusBox.hidden = false;
      statusBox.textContent = 'No ports found in ports.json.';
    }

    applyFilter();
    searchInput.addEventListener('input', applyFilter);
  }

  async function loadSourceInfo() {
    var target = document.getElementById('source-url-text');
    if (!target) return;
    try {
      var res = await fetch('010_6is69.source.json', { cache: 'no-cache' });
      if (!res.ok) return;
      var info = await res.json();
      if (info && typeof info.url === 'string') target.textContent = info.url;
    } catch (err) { /* keep the static fallback text */ }
  }

  loadSourceInfo();
  load();
})();
