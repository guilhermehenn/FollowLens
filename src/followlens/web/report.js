(() => {
  'use strict';

  const root = document.documentElement;
  const el = selector => document.querySelector(selector);
  const all = selector => Array.from(document.querySelectorAll(selector));
  const cards = all('.category');
  const tabs = el('.cards');
  const explorer = el('#explorar');
  const title = el('#active-title');
  const controls = el('.toolbar');
  const input = el('#query');
  const order = el('#order');
  const size = el('#size');
  const clear = el('#clear');
  const shortcut = el('#shortcut');
  const empty = el('.empty');
  const bottom = el('.bottom');
  const bottomPager = el('.bottom-pager');
  const ranges = all('.range');
  const steps = all('.step');
  const rowTemplate = el('#profile-row').content.firstElementChild;
  const theme = el('#theme');
  const dark = matchMedia('(prefers-color-scheme: dark)');
  const compact = matchMedia('(max-width: 760px)');
  const narrow = matchMedia('(max-width: 555px)');
  const printMedia = matchMedia('print');

  function isDark() {
    return root.dataset.theme ? root.dataset.theme === 'dark' : dark.matches;
  }

  function themeText() {
    const label = isDark() ? 'Usar tema claro' : 'Usar tema escuro';
    theme.setAttribute('aria-label', label);
    theme.title = label;
  }

  theme.addEventListener('click', () => {
    root.dataset.theme = isDark() ? 'light' : 'dark';
    themeText();
  });
  dark.addEventListener('change', themeText);
  themeText();

  const normalize = text => text.normalize('NFKD').replace(/[\u0300-\u036f]/g, '')
    .toLocaleLowerCase('pt-BR').replace(/\s+/g, ' ').trim();
  const collator = new Intl.Collator('pt-BR', { sensitivity: 'base', numeric: true });
  const format = new Intl.NumberFormat('pt-BR').format;
  const alphabet = (a, b) => collator.compare(a.key, b.key) || collator.compare(a.user, b.user);
  const options = {
    newest: 'Mais recentes', oldest: 'Mais antigos', az: 'Usuário A–Z', za: 'Usuário Z–A', name: 'Nome A–Z'
  };
  // Registros sem data ou nome ficam por último nos dois sentidos.
  const comparators = {
    newest: (a, b) => b.ts - a.ts || alphabet(a, b),
    oldest: (a, b) => Number(!a.ts) - Number(!b.ts) || a.ts - b.ts || alphabet(a, b),
    az: alphabet,
    za: (a, b) => alphabet(b, a),
    name: (a, b) => Number(!a.name) - Number(!b.name) || collator.compare(a.name, b.name) || alphabet(a, b)
  };

  const lists = all('.listing').map((section, index) => ({
    section,
    card: cards[index],
    list: section.querySelector('.page'),
    table: section.querySelector('.table-wrap'),
    rows: null,
    query: '',
    page: 0,
    perPage: 25,
    frame: 0,
    sort: ''
  }));
  function indexFromUrl() {
    const index = lists.findIndex(state => '#' + state.section.id === location.hash);
    if (index >= 0) return index;
    const populated = lists.findIndex(state => state.list);
    return populated >= 0 ? populated : Math.max(0, lists.findIndex(state => !state.section.dataset.unavailable));
  }
  let selected = indexFromUrl();

  // Cada lote contém tuplas ReportRow produzidas em report.py. Trate nomes como texto.
  function prepare(state) {
    if (state.rows) return;
    state.rows = [];
    for (const batch of state.section.querySelectorAll('template.profiles')) {
      for (const [user, display, ts, iso, label] of JSON.parse(batch.content.textContent)) {
        state.rows.push({
          user, display, ts, iso, label,
          key: user.replace(/[_.]/g, ''),
          name: display ? normalize(display) : ''
        });
      }
      batch.remove();
    }
    if (!state.rows.length) {
      state.section.tabIndex = 0;
      return;
    }
    state.keys = ['az', 'za'];
    if (state.rows.some(row => row.ts)) state.keys.unshift('newest', 'oldest');
    if (state.rows.some(row => row.name)) state.keys.push('name');
    state.sort = state.keys[0];
  }

  function createRow(row, pending) {
    const node = rowTemplate.cloneNode(true);
    const avatar = node.querySelector('.avatar');
    const handle = node.querySelector('.handle');
    const extra = node.querySelector('.extra');
    const link = node.querySelector('a.profile');
    node.dataset.u = row.user;
    let color = 0;
    for (const char of row.user) color = (color * 31 + char.charCodeAt(0)) % 8;
    avatar.classList.add('av' + color);
    avatar.textContent = row.user.match(/[a-z0-9]/i)?.[0].toUpperCase() || '_';
    handle.textContent = '@' + row.user;
    if (row.display) {
      const name = document.createElement('bdi');
      name.textContent = row.display;
      if (pending) {
        name.className = 'request-name';
        handle.append(name);
      } else {
        extra.append(name);
      }
    }
    if (row.ts) {
      const time = document.createElement('time');
      time.dateTime = row.iso;
      time.textContent = row.label;
      if (pending) {
        const hour = document.createElement('span');
        hour.className = 'request-hour';
        hour.textContent = ' · ' + row.iso.slice(11, 16);
        time.append(hour);
        time.setAttribute('aria-label', 'Pedido enviado em ' + row.label + ' às ' + row.iso.slice(11, 16));
      }
      extra.append(time);
    }
    if (!extra.hasChildNodes()) {
      extra.classList.add('none');
      extra.textContent = '—';
      extra.setAttribute('aria-label', 'Não informado');
    }
    if (link) {
      link.href = 'https://www.instagram.com/' + encodeURIComponent(row.user) + '/';
      link.setAttribute('aria-label', 'Ver perfil de @' + row.user + ' no Instagram em nova aba');
    }
    return node;
  }

  function clearRows(state) {
    if (!state.list) return;
    cancelAnimationFrame(state.frame);
    state.list.removeAttribute('aria-busy');
    state.list.replaceChildren();
  }

  function showRows(state, rows, { printing = false, focusUser } = {}) {
    clearRows(state);
    const pending = state.section.id === 'pendentes';
    // Em "Todos", ceda tempo ao navegador entre lotes. Uma nova busca cancela o lote anterior.
    const batchSize = printing ? rows.length : 250;
    let index = 0;
    function appendBatch() {
      const fragment = document.createDocumentFragment();
      const end = Math.min(index + batchSize, rows.length);
      let restoreFocus;
      while (index < end) {
        const row = rows[index++];
        const node = createRow(row, pending);
        if (focusUser === row.user) restoreFocus = node.querySelector('a.profile');
        fragment.append(node);
      }
      state.list.append(fragment);
      restoreFocus?.focus({ preventScroll: true });
      if (index < rows.length) {
        state.list.setAttribute('aria-busy', 'true');
        state.frame = requestAnimationFrame(appendBatch);
      } else {
        state.list.removeAttribute('aria-busy');
      }
    }
    appendBatch();
  }

  function matchesFor(state) {
    if (state.lastSort !== state.sort) {
      state.rows.sort(comparators[state.sort]);
      state.lastSort = state.sort;
      state.lastQuery = null;
    }
    const raw = normalize(state.query);
    if (state.lastQuery !== raw) {
      const query = raw.replace(/^@/, '').trim();
      const onlyUser = raw.startsWith('@');
      state.matches = query ? state.rows.filter(row =>
        row.user.includes(query) || (!onlyUser && row.name.includes(query))
      ) : state.rows;
      state.lastQuery = raw;
    }
    return state.matches;
  }

  function updatePager(total, start, end, limit) {
    const paginated = total > limit;
    let text = total === 1 ? '1 perfil' : format(total) + ' perfis';
    if (paginated) text = format(start + 1) + '–' + format(end) + ' de ' + format(total);
    for (const range of ranges) range.textContent = text;
    for (const step of steps) {
      step.disabled = step.dataset.go === '-1' ? start === 0 : end === total;
      step.hidden = !paginated;
    }
    bottom.hidden = total <= 25;
    bottomPager.hidden = !paginated;
  }

  function render(focusUser) {
    const state = lists[selected];
    controls.hidden = !state.rows.length;
    if (controls.hidden) {
      empty.hidden = bottom.hidden = true;
      return;
    }
    const matches = matchesFor(state);
    const total = matches.length;
    const limit = state.perPage || state.rows.length;
    state.page = Math.max(0, Math.min(state.page, Math.ceil(total / limit) - 1));
    const start = state.page * limit;
    const end = Math.min(total, start + limit);
    showRows(state, state.perPage ? matches.slice(start, end) : matches, { focusUser });
    clear.hidden = !state.query;
    shortcut.hidden = !!state.query;
    state.table.hidden = total === 0;
    empty.hidden = total !== 0;
    updatePager(total, start, end, limit);
  }

  function searchLabel() {
    const hasName = lists[selected].keys?.includes('name');
    const label = hasName ? 'Buscar por nome ou @usuário' : 'Buscar por @usuário';
    input.placeholder = narrow.matches ? (hasName ? 'Nome ou @' : 'Buscar @') : label;
    input.setAttribute('aria-label', label + ' na lista ' + title.textContent);
  }
  narrow.addEventListener('change', searchLabel);

  function choose(index) {
    if (index !== selected) clearRows(lists[selected]);
    selected = index;
    const current = lists[index];
    prepare(current);
    const zone = current.section.querySelector('.zone');
    title.textContent = zone ? 'Pedidos enviados · ' + zone.textContent : current.card.querySelector('.clabel').textContent;
    title.className = 'interactive ' + current.section.id;
    size.value = String(current.perPage);
    size.parentElement.hidden = current.rows.length <= 25;
    order.parentElement.hidden = current.rows.length <= 1;
    lists.forEach((state, i) => {
      state.card.setAttribute('aria-selected', String(i === index));
      state.card.tabIndex = i === index ? 0 : -1;
      state.section.hidden = i !== index;
    });
    if (current.keys) {
      input.value = current.query;
      searchLabel();
      order.replaceChildren(...current.keys.map(key => new Option(options[key], key)));
      order.value = current.sort;
    }
    render();
  }

  function activate(index) {
    if (index !== selected) choose(index);
    const hash = '#' + lists[index].section.id;
    if (location.hash === hash) return;
    try {
      history.pushState(null, '', hash);
    } catch {
      // Alguns visualizadores de arquivos locais restringem a API de histórico.
      location.hash = hash;
    }
  }

  function syncLocation() {
    const index = indexFromUrl();
    if (index !== selected) choose(index);
    if (location.hash === '#' + lists[index].section.id) {
      alignAnchor();
      requestAnimationFrame(toToolbar);
    }
  }
  // O navegador pode voltar à âncora após carregar a fonte. Reserve o espaço real
  // do título e dos filtros também para essa rolagem nativa.
  function alignAnchor() {
    const section = lists[selected].section;
    section.style.scrollMarginTop = (section.offsetTop - explorer.offsetTop + 12) + 'px';
  }
  window.addEventListener('hashchange', syncLocation);
  window.addEventListener('popstate', syncLocation);
  window.addEventListener('load', syncLocation, { once: true });

  function runSearch() {
    lists[selected].query = input.value;
    lists[selected].page = 0;
    render();
  }

  function clearSearch() {
    input.value = '';
    runSearch();
    input.focus();
  }

  function toToolbar() {
    if (explorer.getBoundingClientRect().top < 0) explorer.scrollIntoView({ block: 'start' });
  }

  // Imprimir inclui todas as listas. Ao sair, restabeleça os filtros e a página.
  let printing = false;
  let focusedBeforePrint;
  function setPrinting(enabled) {
    if (printing === enabled) return;
    printing = enabled;
    if (printing) focusedBeforePrint = document.activeElement?.closest('li[data-u]')?.dataset.u;
    for (const state of lists) {
      if (!state.list) continue;
      if (printing) {
        prepare(state);
        showRows(state, state.rows, { printing: true });
      } else {
        clearRows(state);
      }
    }
    if (!printing) {
      render(focusedBeforePrint);
      focusedBeforePrint = undefined;
    }
  }
  window.addEventListener('beforeprint', () => setPrinting(true));
  window.addEventListener('afterprint', () => setPrinting(false));
  printMedia.addEventListener('change', event => setPrinting(event.matches));

  tabs.setAttribute('role', 'tablist');
  const orientation = () => tabs.setAttribute('aria-orientation', compact.matches ? 'vertical' : 'horizontal');
  orientation();
  compact.addEventListener('change', orientation);
  lists.forEach(({ card, section }, i) => {
    card.setAttribute('role', 'tab');
    section.setAttribute('role', 'tabpanel');
    card.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      activate(i);
    });
    card.addEventListener('keydown', event => {
      if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || event.isComposing) return;
      const n = cards.length;
      const next = { ArrowRight: (i + 1) % n, ArrowLeft: (i + n - 1) % n, Home: 0, End: n - 1, ' ': i };
      if (compact.matches) {
        next.ArrowUp = next.ArrowLeft;
        next.ArrowDown = next.ArrowRight;
      }
      if (!Object.prototype.hasOwnProperty.call(next, event.key)) return;
      event.preventDefault();
      activate(next[event.key]);
      cards[selected].focus();
    });
  });

  input.addEventListener('input', runSearch);
  clear.addEventListener('click', clearSearch);
  el('#reset').addEventListener('click', clearSearch);
  order.addEventListener('change', () => {
    lists[selected].sort = order.value;
    lists[selected].page = 0;
    render();
  });
  size.addEventListener('change', () => {
    const state = lists[selected];
    const pos = state.page * state.perPage;
    state.perPage = Number(size.value);
    state.page = state.perPage ? Math.floor(pos / state.perPage) : 0;
    render();
    toToolbar();
  });
  for (const step of steps) {
    step.addEventListener('click', () => {
      const fromBottom = step.closest('.bottom');
      lists[selected].page += Number(step.dataset.go);
      render();
      toToolbar();
      if (fromBottom || step.disabled) {
        const next = el('.top-pager [data-go="' + step.dataset.go + '"]:not(:disabled)')
          || el('.top-pager button:not(:disabled)');
        next?.focus({ preventScroll: true });
      }
    });
  }
  document.addEventListener('keydown', event => {
    if (event.ctrlKey || event.metaKey || event.altKey || event.isComposing || controls.hidden) return;
    if (event.key === '/' && !['INPUT', 'SELECT', 'TEXTAREA'].includes(event.target.tagName)) {
      event.preventDefault();
      input.focus();
      input.select();
    }
    if (event.key === 'Escape' && event.target.tagName !== 'SELECT' && input.value) {
      event.preventDefault();
      clearSearch();
    }
  });
  el('#to-controls').addEventListener('click', () => {
    toToolbar();
    input.focus({ preventScroll: true });
  });
  el('#back').addEventListener('click', () => {
    window.scrollTo(0, 0);
    const card = cards[selected];
    const target = card.getBoundingClientRect().bottom <= innerHeight ? card : el('h1');
    target.focus({ preventScroll: true });
  });
  choose(selected);
  root.classList.add('js');
  if (location.hash) alignAnchor();
  setPrinting(printMedia.matches);
})();
