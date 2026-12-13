/* @ds-bundle: {"format":4,"namespace":"TripWeaver","components":[{"name":"Button"},{"name":"ChoiceGroup"},{"name":"Counter"},{"name":"Slider"},{"name":"Chip"},{"name":"ProgressBar"},{"name":"Tabs"},{"name":"TimelineBlock"},{"name":"StatTile"},{"name":"BudgetGauge"},{"name":"Toast"},{"name":"Drawer"},{"name":"Skeleton"}]} */
(function () {
  'use strict';
  var React = window.React;
  var h = React.createElement;
  var useState = React.useState, useRef = React.useRef, useEffect = React.useEffect;
  var uid = 0;
  function useId(prefix) { var r = useRef(null); if (!r.current) r.current = 'tw-' + prefix + '-' + (++uid); return r.current; }
  function cx() { return Array.prototype.filter.call(arguments, Boolean).join(' '); }
  /* Controlled when `value` is given, otherwise keeps its own state. */
  function useValue(value, initial, onChange) {
    var s = useState(initial);
    var current = value !== undefined ? value : s[0];
    return [current, function (next) { if (value === undefined) s[1](next); if (onChange) onChange(next); }];
  }
  function formatINR(n) { return '₹' + Math.round(n).toLocaleString('en-IN'); }

  /* ---------- Icons: original 24px stroke set ---------- */
  var PATHS = {
    check: 'M5 12.5l4.5 4.5L19 7.5',
    plus: 'M12 5v14M5 12h14',
    minus: 'M5 12h14',
    close: 'M6 6l12 12M18 6L6 18',
    lock: 'M7 11V8a5 5 0 0 1 10 0v3M5 11h14v10H5z',
    unlock: 'M7 11V8a5 5 0 0 1 9.6-2M5 11h14v10H5z',
    verified: 'M12 3l7.5 3v5.5c0 4.6-3.2 8-7.5 9.5-4.3-1.5-7.5-4.9-7.5-9.5V6zM8.5 12l2.5 2.5 4.5-5',
    info: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v6M12 7.5v.5',
    alert: 'M12 4l9.5 16.5h-19zM12 10v4.5M12 17.5v.5',
    mountain: 'M3 19l6-11 4 7 2.5-3.5L21 19z',
    wave: 'M3 9c3-3 6 3 9 0s6-3 9 0M3 15c3-3 6 3 9 0s6-3 9 0',
    food: 'M3 11h18a9 9 0 0 1-18 0zM9 4v3M13 3v4M17 4v3',
    heritage: 'M4 21h16M6 21V11M10 21V11M14 21V11M18 21V11M3 10l9-7 9 7z',
    leaf: 'M5 19C5 9 11 4 20 4c0 10-6 15-15 15zM5 19l8-8',
    user: 'M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21c0-4.4 3.6-7 8-7s8 2.6 8 7',
    pin: 'M12 21s7-6.2 7-11.5a7 7 0 1 0-14 0C5 14.8 12 21 12 21zM12 12a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z'
  };
  function Icon(p) {
    var size = p.size || 20;
    return h('svg', { className: cx('tw-icon', p.className), width: size, height: size, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round', role: p.label ? 'img' : undefined, 'aria-label': p.label, 'aria-hidden': p.label ? undefined : true, focusable: 'false' },
      h('path', { d: PATHS[p.name] || PATHS.info }));
  }

  /* ---------- Button ---------- */
  function Button(p) {
    var variant = p.variant || 'primary';
    var rest = Object.assign({}, p);
    ['variant', 'size', 'loading', 'icon', 'children', 'className', 'onClick'].forEach(function (k) { delete rest[k]; });
    return h('button', Object.assign({ type: 'button' }, rest, {
      className: cx('tw-btn', 'tw-btn-' + variant, p.size === 'sm' && 'tw-btn-sm', p.className),
      'aria-busy': p.loading || undefined, 'aria-disabled': p.loading || undefined,
      onClick: function (e) { if (p.loading) { e.preventDefault(); return; } if (p.onClick) p.onClick(e); }
    }), p.loading ? h('span', { className: 'tw-spinner', 'aria-hidden': true }) : (p.icon ? h(Icon, { name: p.icon, size: 18 }) : null), h('span', null, p.children));
  }

  /* ---------- ChoiceGroup: native radios / checkboxes ---------- */
  function ChoiceGroup(p) {
    var multi = !!p.multiple;
    var name = useId('choice');
    var st = useValue(p.value, p.defaultValue !== undefined ? p.defaultValue : (multi ? [] : null), p.onChange);
    var value = st[0], set = st[1];
    return h('fieldset', { className: 'tw-choices' },
      h('legend', { className: 'tw-legend' }, p.legend),
      p.hint ? h('p', { className: 'tw-hint' }, p.hint) : null,
      h('div', { className: 'tw-choice-grid' }, p.options.map(function (o) {
        var on = multi ? value.indexOf(o.value) !== -1 : value === o.value;
        return h('label', { key: o.value, className: cx('tw-choice', on && 'is-on') },
          h('input', { type: multi ? 'checkbox' : 'radio', name: name, value: o.value, checked: on,
            onChange: function () { set(multi ? (on ? value.filter(function (v) { return v !== o.value; }) : value.concat(o.value)) : o.value); } }),
          h('span', { className: cx('tw-tick', !multi && 'is-round'), 'aria-hidden': true }, on ? h(Icon, { name: 'check', size: 14 }) : null),
          o.icon ? h(Icon, { name: o.icon, size: 28, className: 'tw-choice-icon' }) : null,
          h('span', { className: 'tw-choice-label' }, o.label),
          o.description ? h('span', { className: 'tw-choice-desc' }, o.description) : null);
      })));
  }

  /* ---------- Counter ---------- */
  function Counter(p) {
    var min = p.min === undefined ? 0 : p.min, max = p.max === undefined ? 20 : p.max;
    var id = useId('counter');
    var st = useValue(p.value, p.defaultValue === undefined ? min : p.defaultValue, p.onChange);
    var v = st[0];
    var noun = (p.itemName || p.label).toLowerCase();
    function step(d) { var n = Math.min(max, Math.max(min, v + d)); if (n !== v) st[1](n); }
    function btn(d, icon, verb, off) {
      return h('button', { type: 'button', className: 'tw-round', 'aria-label': verb + ' ' + noun, 'aria-disabled': off || undefined, onClick: function () { step(d); } }, h(Icon, { name: icon, size: 18 }));
    }
    return h('div', { className: 'tw-counter', role: 'group', 'aria-labelledby': id },
      h('div', null, h('div', { className: 'tw-field-label', id: id }, p.label), p.hint ? h('div', { className: 'tw-hint' }, p.hint) : null),
      h('div', { className: 'tw-counter-ctl' }, btn(-1, 'minus', 'Remove', v <= min), h('output', { className: 'tw-counter-value', 'aria-live': 'polite' }, v), btn(1, 'plus', 'Add', v >= max)));
  }

  /* ---------- Slider: native range ---------- */
  function Slider(p) {
    var min = p.min === undefined ? 0 : p.min, max = p.max === undefined ? 100 : p.max;
    var id = useId('slider');
    var st = useValue(p.value, p.defaultValue === undefined ? min : p.defaultValue, p.onChange);
    var v = st[0];
    var fmt = p.format || String;
    var pct = max > min ? ((v - min) / (max - min)) * 100 : 0;
    return h('div', { className: 'tw-slider' },
      h('div', { className: 'tw-row' }, h('label', { className: 'tw-field-label', htmlFor: id }, p.label), h('span', { className: 'tw-slider-value', 'aria-hidden': true }, fmt(v))),
      h('input', { id: id, type: 'range', min: min, max: max, step: p.step || 1, value: v, 'aria-valuetext': fmt(v), style: { '--tw-pct': pct + '%' }, onChange: function (e) { st[1](Number(e.target.value)); } }),
      h('div', { className: 'tw-row tw-hint', 'aria-hidden': true }, h('span', null, fmt(min)), h('span', null, fmt(max))));
  }

  /* ---------- Chip ---------- */
  function Chip(p) {
    var cls = cx('tw-chip', 'tw-chip-' + (p.tone || 'neutral'), p.selected && 'is-on');
    var inner = [p.icon ? h(Icon, { key: 'i', name: p.icon, size: 14 }) : null, h('span', { key: 't' }, p.children)];
    if (p.onToggle) return h('button', { type: 'button', className: cx(cls, 'tw-chip-btn'), 'aria-pressed': !!p.selected, onClick: function () { p.onToggle(!p.selected); } }, p.selected ? h(Icon, { name: 'check', size: 14 }) : null, inner);
    if (p.onRemove) return h('span', { className: cls }, inner, h('button', { type: 'button', className: 'tw-chip-x', 'aria-label': 'Remove ' + (p.removeLabel || p.children), onClick: p.onRemove }, h(Icon, { name: 'close', size: 14 })));
    return h('span', { className: cls }, inner);
  }

  /* ---------- ProgressBar ---------- */
  function ProgressBar(p) {
    var max = p.max || 100, v = Math.min(max, Math.max(0, p.value));
    var id = useId('progress');
    var text = p.valueText || Math.round((v / max) * 100) + '%';
    return h('div', { className: 'tw-progress' },
      h('div', { className: 'tw-row' }, h('span', { className: 'tw-field-label', id: id }, p.label), h('span', { className: 'tw-hint' }, text)),
      h('div', { className: 'tw-track', role: 'progressbar', 'aria-labelledby': id, 'aria-valuemin': 0, 'aria-valuemax': max, 'aria-valuenow': v, 'aria-valuetext': text },
        h('div', { className: 'tw-fill', style: { width: (v / max) * 100 + '%' } })));
  }

  /* ---------- Tabs: WAI-ARIA tabs pattern ---------- */
  function Tabs(p) {
    var base = useId('tabs');
    var st = useValue(p.value, p.defaultValue !== undefined ? p.defaultValue : p.items[0].id, p.onChange);
    var cur = st[0];
    var refs = useRef({});
    function onKey(e, i) {
      var n = p.items.length, to = null;
      if (e.key === 'ArrowRight') to = (i + 1) % n; else if (e.key === 'ArrowLeft') to = (i - 1 + n) % n; else if (e.key === 'Home') to = 0; else if (e.key === 'End') to = n - 1;
      if (to === null) return;
      e.preventDefault(); var id = p.items[to].id; st[1](id); refs.current[id].focus();
    }
    return h('div', { className: 'tw-tabs' },
      h('div', { className: 'tw-tablist', role: 'tablist', 'aria-label': p.label }, p.items.map(function (it, i) {
        var on = it.id === cur;
        return h('button', { key: it.id, type: 'button', role: 'tab', id: base + '-t-' + it.id, 'aria-selected': on, 'aria-controls': base + '-p-' + it.id, tabIndex: on ? 0 : -1,
          ref: function (el) { refs.current[it.id] = el; }, className: cx('tw-tab', on && 'is-on'), onClick: function () { st[1](it.id); }, onKeyDown: function (e) { onKey(e, i); } },
          it.day ? h('span', { className: 'tw-daydot tw-day-' + it.day, 'aria-hidden': true }, it.day) : null, it.label);
      })),
      p.items.map(function (it) { return h('div', { key: it.id, role: 'tabpanel', id: base + '-p-' + it.id, 'aria-labelledby': base + '-t-' + it.id, hidden: it.id !== cur, tabIndex: 0, className: 'tw-tabpanel' }, it.content); }));
  }

  /* ---------- TimelineBlock ---------- */
  function TimelineBlock(p) {
    var id = useId('block');
    var st = useValue(p.locked, false, p.onLockChange);
    var locked = st[0];
    var day = p.day || 1;
    var cost = p.costMin === p.costMax ? formatINR(p.costMin) : formatINR(p.costMin) + ' – ' + formatINR(p.costMax);
    return h('article', { className: cx('tw-block', locked && 'is-locked'), 'aria-labelledby': id },
      h('div', { className: 'tw-rail', 'aria-hidden': true }, h('span', { className: 'tw-daydot tw-day-' + day }, day), h('span', { className: 'tw-rail-line tw-day-' + day })),
      h('div', { className: 'tw-card' },
        h('div', { className: 'tw-row tw-row-top' },
          h('div', null, h('p', { className: 'tw-time' }, h('span', { className: 'tw-sr' }, 'Day ' + day + ', '), p.time), h('h3', { className: 'tw-title', id: id }, p.title)),
          h('button', { type: 'button', className: cx('tw-round', locked && 'is-on'), 'aria-pressed': locked, 'aria-label': 'Lock ' + p.title, title: locked ? 'Locked: replanning keeps this' : 'Lock so replanning keeps this', onClick: function () { st[1](!locked); } }, h(Icon, { name: locked ? 'lock' : 'unlock', size: 18 }))),
        h('div', { className: 'tw-meta' },
          h('span', { className: 'tw-cost' }, cost), p.costNote ? h('span', { className: 'tw-hint' }, p.costNote) : null,
          p.verified ? h('span', { className: 'tw-verified' }, h(Icon, { name: 'verified', size: 14 }), h('span', null, 'Verified ' + p.verified.on)) : h('span', { className: 'tw-estimate' }, h(Icon, { name: 'info', size: 14 }), h('span', null, 'Estimate'))),
        p.reasons && p.reasons.length ? h('div', { className: 'tw-why' }, h('p', { className: 'tw-why-label' }, 'Why this fits you'),
          h('ul', { className: 'tw-chiplist' }, p.reasons.map(function (r) { return h('li', { key: r }, h(Chip, { tone: 'brand' }, r)); }))) : null,
        locked ? h('p', { className: 'tw-locknote' }, 'Locked. Replanning will keep this stop.') : null));
  }

  /* ---------- StatTile ---------- */
  function StatTile(p) {
    return h('div', { className: 'tw-stat' },
      h('p', { className: 'tw-stat-label' }, p.icon ? h(Icon, { name: p.icon, size: 16 }) : null, p.label),
      h('p', { className: 'tw-stat-value' }, p.value),
      p.hint ? h('p', { className: cx('tw-stat-hint', p.tone && 'tw-tone-' + p.tone) }, p.hint) : null);
  }

  /* ---------- BudgetGauge ---------- */
  function budgetState(spent, budget) {
    var ratio = budget > 0 ? spent / budget : (spent > 0 ? Infinity : 0);
    if (ratio > 1) return { key: 'over', icon: 'alert', ratio: ratio, text: formatINR(spent - budget) + ' over budget' };
    if (ratio >= 0.9) return { key: 'near', icon: 'info', ratio: ratio, text: 'Close to budget: ' + formatINR(budget - spent) + ' left' };
    return { key: 'ok', icon: 'check', ratio: ratio, text: formatINR(budget - spent) + ' left' };
  }
  function BudgetGauge(p) {
    var s = budgetState(p.spent, p.budget);
    var fill = Math.min(1, s.ratio) * 100;
    var label = p.label || 'Trip budget';
    var arc = 'M14 100 A86 86 0 0 1 186 100';
    return h('div', { className: 'tw-gauge tw-gauge-' + s.key },
      h('div', { className: 'tw-gauge-dial', role: 'meter', 'aria-label': label, 'aria-valuemin': 0, 'aria-valuemax': p.budget, 'aria-valuenow': Math.min(p.spent, p.budget), 'aria-valuetext': formatINR(p.spent) + ' of ' + formatINR(p.budget) + '. ' + s.text },
        h('svg', { viewBox: '0 0 200 112', 'aria-hidden': true },
          h('path', { d: arc, className: 'tw-gauge-track', pathLength: 100 }),
          fill > 0 ? h('path', { d: arc, className: 'tw-gauge-fill', pathLength: 100, strokeDasharray: fill + ' 100' }) : null),
        h('div', { className: 'tw-gauge-num' }, h('span', { className: 'tw-stat-value' }, formatINR(p.spent)), h('span', { className: 'tw-hint' }, 'of ' + formatINR(p.budget)))),
      h('p', { className: 'tw-gauge-status' }, h(Icon, { name: s.icon, size: 16 }), h('span', null, s.text)));
  }

  /* ---------- Toast ---------- */
  function Toast(p) {
    var tone = p.tone || 'info';
    var icon = tone === 'success' ? 'check' : (tone === 'info' ? 'info' : 'alert');
    return h('div', { className: cx('tw-toast', 'tw-toast-' + tone), role: tone === 'danger' ? 'alert' : 'status' },
      h('span', { className: 'tw-toast-icon' }, h(Icon, { name: icon, size: 18 })),
      h('div', { className: 'tw-toast-body' }, h('p', { className: 'tw-toast-title' }, p.title), p.children ? h('p', { className: 'tw-hint' }, p.children) : null),
      p.actionLabel ? h(Button, { variant: 'tertiary', size: 'sm', onClick: p.onAction }, p.actionLabel) : null,
      p.onDismiss ? h('button', { type: 'button', className: 'tw-round tw-round-plain', 'aria-label': 'Dismiss notification', onClick: p.onDismiss }, h(Icon, { name: 'close', size: 16 })) : null);
  }

  /* ---------- Drawer: native <dialog> gives focus trap, Esc and inert page ---------- */
  function Drawer(p) {
    var ref = useRef(null);
    var id = useId('drawer');
    useEffect(function () {
      var d = ref.current; if (!d || p.inline) return;
      if (p.open && !d.open) d.showModal(); else if (!p.open && d.open) d.close();
    }, [p.open, p.inline]);
    var body = [
      h('div', { key: 'h', className: 'tw-drawer-head' }, h('h2', { id: id, className: 'tw-drawer-title' }, p.title),
        h('button', { type: 'button', className: 'tw-round tw-round-plain', 'aria-label': 'Close ' + p.title, onClick: p.onClose }, h(Icon, { name: 'close', size: 18 }))),
      h('div', { key: 'b', className: 'tw-drawer-body' }, p.children),
      p.footer ? h('div', { key: 'f', className: 'tw-drawer-foot' }, p.footer) : null];
    if (p.inline) return h('section', { className: 'tw-drawer is-inline', 'aria-labelledby': id }, body);
    return h('dialog', { ref: ref, className: 'tw-drawer', 'aria-labelledby': id,
      onCancel: function (e) { e.preventDefault(); if (p.onClose) p.onClose(); },
      onClick: function (e) { if (e.target === ref.current && p.onClose) p.onClose(); } }, body);
  }

  /* ---------- Skeleton ---------- */
  function Skeleton(p) {
    var variant = p.variant || 'text';
    var shapes;
    if (variant === 'block') shapes = h('div', { className: 'tw-card tw-skel-card' }, h('span', { className: 'tw-bone', style: { width: '30%' } }), h('span', { className: 'tw-bone tw-bone-title' }), h('span', { className: 'tw-bone', style: { width: '45%' } }), h('span', { className: 'tw-bone tw-bone-pill' }));
    else if (variant === 'stat') shapes = h('div', { className: 'tw-stat' }, h('span', { className: 'tw-bone', style: { width: '50%' } }), h('span', { className: 'tw-bone tw-bone-title' }));
    else { shapes = []; for (var i = 0, n = p.lines || 3; i < n; i++) shapes.push(h('span', { key: i, className: 'tw-bone', style: { width: i === n - 1 && n > 1 ? '60%' : '100%' } })); }
    return h('div', { className: 'tw-skel', role: 'status' }, h('span', { className: 'tw-sr' }, p.label || 'Loading'), h('div', { 'aria-hidden': true, className: 'tw-skel-inner' }, shapes));
  }

  window.TripWeaver = { Icon: Icon, Button: Button, ChoiceGroup: ChoiceGroup, Counter: Counter, Slider: Slider, Chip: Chip, ProgressBar: ProgressBar, Tabs: Tabs, TimelineBlock: TimelineBlock, StatTile: StatTile, BudgetGauge: BudgetGauge, budgetState: budgetState, Toast: Toast, Drawer: Drawer, Skeleton: Skeleton, formatINR: formatINR };
})();
