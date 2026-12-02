/* Slides Motion for HTML decks: one state owner, native animations, zero injected UI.
   Reveals hide content until their beat; accents (highlight, pulse) emphasise content in their beat. */
(() => {
  'use strict';
  const params = new URLSearchParams(location.search);
  if (params.get('export') === '1') return;
  const frame = () => new Promise(resolve => requestAnimationFrame(resolve));
  const running = new Set();
  const effects = new Set(['fade', 'rise', 'grow']);
  const accentKinds = new Set(['highlight', 'pulse']);
  const interactive = 'a[href],button,input,label,textarea,select,summary,video,audio,[contenteditable]:not([contenteditable="false"]),[role="button"],[role="slider"],[data-hsm-interactive]';
  const root = document.documentElement;
  const listeners = new AbortController();
  let failed = false;
  let cleanup = () => {};
  function fallback(error) {
    if (failed) return;
    failed = true;
    listeners.abort();
    cleanup();
    for (const animation of running) animation.cancel();
    running.clear();
    root.classList.remove('hsm-ready');
    delete root.dataset.hsmReady;
    root.dataset.hsmError = error?.message || String(error);
    document.querySelectorAll('.hsm-hidden').forEach(el => { el.classList.remove('hsm-hidden'); el.removeAttribute('aria-hidden'); });
    document.querySelectorAll('.hsm-mark').forEach(el => { el.classList.remove('hsm-mark'); el.style.removeProperty('--hsm-mark'); });
    document.querySelectorAll('.hsm-slide').forEach(el => { el.inert = false; el.removeAttribute('aria-hidden'); });
    console.error('Motion enhancement declined; original static slides remain visible.', error);
  }
  function guard(action) {
    return (...args) => {
      if (failed) return;
      try {
        const result = action(...args);
        return result?.then ? result.catch(fallback) : result;
      } catch (error) { fallback(error); }
    };
  }
  function on(target, type, action, options = {}) {
    target.addEventListener(type, guard(action), { ...(typeof options === 'boolean' ? { capture: options } : options), signal: listeners.signal });
  }

  async function boot() {
    if (document.readyState !== 'complete') await new Promise(resolve => addEventListener('load', resolve, { once: true }));
    await document.fonts?.ready;
    await frame();
    await frame();
    const config = JSON.parse(document.querySelector('script[data-hsm-config]').textContent);
    const deck = document.querySelector(config.deck || '.deck');
    const slides = [...document.querySelectorAll(config.slides || '.deck > .slide')];
    if (!deck || !slides.length || slides.some(slide => !deck.contains(slide))) throw new Error('No compatible vertical slide deck found');
    const stages = slides.map(slide => slide.querySelector(config.stage || '.stage') || slide);
    const media = matchMedia('(prefers-reduced-motion: reduce)');
    let enabled = params.get('motion') !== 'off' && !media.matches;
    let explicit = params.has('motion');
    let current = 0;
    let printing = false;
    let ignoreScrollUntil = 0;
    let scrollTimer = 0;
    let resizeTimer = 0;
    let measuring = false;
    let layoutTail = Promise.resolve();
    let layoutRevision = 0;
    cleanup = () => { clearTimeout(scrollTimer); clearTimeout(resizeTimer); enabled = false; };
    let pointerStart = null;
    let moved = false;
    const records = slides.map(() => []);
    const accents = slides.map(() => []);
    const steps = slides.map(() => 0);
    const maximum = slides.map(() => 0);

    function register(index, el, rule) {
      const step = Number(rule.step);
      const delay = Number(rule.delay ?? 0);
      const effect = rule.effect || 'fade';
      if (!Number.isInteger(step) || step < 1 || !Number.isFinite(delay) || delay < 0 || !effects.has(effect)) throw new Error(`Invalid motion rule on page ${index + 1}`);
      if (records[index].some(record => record.el === el)) throw new Error(`Duplicate motion target on page ${index + 1}`);
      const cs = getComputedStyle(el);
      el.dataset.hsm = effect;
      el.dataset.hsmStep = String(step);
      el.dataset.hsmDelay = String(delay);
      records[index].push({ el, step, delay, effect, opacity: Number(cs.opacity), translate: cs.translate, scale: cs.scale, transform: cs.transform, clipPath: cs.clipPath });
      maximum[index] = Math.max(maximum[index], step);
    }
    function registerAccent(index, el, rule) {
      const step = Number(rule.step);
      const delay = Number(rule.delay ?? 0);
      if (!Number.isInteger(step) || step < 1 || !Number.isFinite(delay) || delay < 0 || !accentKinds.has(rule.kind)) throw new Error(`Invalid accent on page ${index + 1}`);
      accents[index].push({ el, step, delay, kind: rule.kind, color: rule.color || 'rgba(255, 211, 77, .35)', scale: getComputedStyle(el).scale });
      maximum[index] = Math.max(maximum[index], step);
    }
    // New decks may use declarative attributes. Existing decks use a separate plan.
    slides.forEach((slide, index) => slide.querySelectorAll('[data-hsm]').forEach(el => register(index, el, { effect: el.dataset.hsm, step: el.dataset.hsmStep, delay: el.dataset.hsmDelay })));
    for (const rule of config.groups || []) {
      const index = rule.page - 1;
      if (!slides[index]) throw new Error(`Motion rule references missing page ${rule.page}`);
      const matches = [...slides[index].querySelectorAll(rule.selector)];
      if (!matches.length || (rule.count != null && matches.length !== rule.count)) throw new Error(`Motion selector count mismatch on page ${rule.page}: ${rule.selector}`);
      matches.forEach(el => register(index, el, rule));   // every match of one target appears together
    }
    for (const rule of config.accents || []) {
      const index = rule.page - 1;
      if (!slides[index]) throw new Error(`Accent references missing page ${rule.page}`);
      const matches = [...slides[index].querySelectorAll(rule.selector)];
      if (!matches.length || (rule.count != null && matches.length !== rule.count)) throw new Error(`Accent selector count mismatch on page ${rule.page}: ${rule.selector}`);
      matches.forEach(el => registerAccent(index, el, rule));
    }
    slides.forEach((slide, index) => {
      // Pages without beats get no element motion: their content simply arrives with the page.
      const used = new Set([...records[index], ...accents[index]].map(item => item.step));
      for (let step = 1; step <= maximum[index]; step++) if (!used.has(step)) throw new Error(`Non-contiguous steps on page ${index + 1}`);
    });

    function cancel() {
      for (const animation of running) animation.cancel();
      running.clear();
    }
    function track(animation) {
      running.add(animation);
      animation.finished.catch(() => {}).finally(() => { running.delete(animation); animation.cancel(); });
    }
    function animate(record) {
      if (!enabled || printing || measuring || !record.el.animate) return;
      const { el, opacity } = record;
      let effect = record.effect;
      if (record.translate !== 'none' && effect === 'rise') effect = 'fade';      // never fight the author's own positioning
      if (effect === 'grow' && (record.transform !== 'none' || record.scale !== 'none')) effect = 'fade';
      let keyframes = [{ opacity: 0 }, { opacity }];
      let duration = 420;
      if (effect === 'grow') {   // a data bar extends from its left baseline; values stay at their final numbers
        keyframes = [{ scale: '0 1', transformOrigin: 'left center', opacity }, { scale: '1 1', transformOrigin: 'left center', opacity }];
        duration = 720;
      } else if (effect === 'rise') {
        keyframes = [{ opacity: 0, translate: '0 14px' }, { opacity, translate: '0 0' }];
        duration = 520;
      }
      track(el.animate(keyframes, { duration, delay: record.delay, easing: 'cubic-bezier(.22,1,.36,1)', fill: 'backwards' }));
    }
    function playAccent(accent) {
      if (!enabled || printing || measuring || !accent.el.animate) return;
      const timing = { delay: accent.delay, easing: 'cubic-bezier(.22,1,.36,1)' };
      if (accent.kind === 'highlight') track(accent.el.animate([{ backgroundSize: '0% 100%' }, { backgroundSize: '100% 100%' }], { ...timing, duration: 600, fill: 'backwards' }));
      else if (accent.scale === 'none') track(accent.el.animate([{ scale: '1' }, { scale: '1.04', offset: .5 }, { scale: '1' }], { ...timing, duration: 500 }));
    }
    function apply(index) {
      const live = enabled && !printing && !measuring;
      for (const record of records[index]) {
        const hidden = live && record.step > steps[index];
        record.el.classList.toggle('hsm-hidden', hidden);
        if (hidden) record.el.setAttribute('aria-hidden', 'true');
        else record.el.removeAttribute('aria-hidden');
      }
      for (const accent of accents[index]) {
        if (accent.kind !== 'highlight') continue;
        const marked = live && accent.step <= steps[index];   // highlights belong to the live talk, never to the static deck
        accent.el.classList.toggle('hsm-mark', marked);
        if (marked) accent.el.style.setProperty('--hsm-mark', accent.color);
        else accent.el.style.removeProperty('--hsm-mark');
      }
    }
    function mark() {
      slides.forEach((slide, index) => {
        slide.inert = !printing && index !== current;
        slide.setAttribute('aria-roledescription', 'slide');
        if (!slide.hasAttribute('role')) slide.setAttribute('role', 'group');
        if (index === current) slide.setAttribute('aria-current', 'page');
        else slide.removeAttribute('aria-current');
        if (!printing && index !== current) slide.setAttribute('aria-hidden', 'true');
        else slide.removeAttribute('aria-hidden');
      });
      dispatchEvent(new CustomEvent('hsm:change', { detail: { page: current + 1, step: enabled ? steps[current] : maximum[current], enabled } }));
    }
    function topOf(index) {
      return slides[index].getBoundingClientRect().top - deck.getBoundingClientRect().top + deck.scrollTop;
    }
    function playPage() {   // one quiet fade for every page turn; content without a beat arrives with the page
      if (!enabled || printing || measuring || config.transition === 'none') return;
      const stage = stages[current];
      track(stage.animate([{ opacity: .35 }, { opacity: Number(getComputedStyle(stage).opacity) }], { duration: 380, easing: 'cubic-bezier(.22,1,.36,1)' }));
    }
    function goTo(index, options = {}) {
      cancel();
      const next = Math.max(0, Math.min(slides.length - 1, index));
      current = next;
      steps[current] = options.complete ? maximum[current] : 0;
      apply(current);
      ignoreScrollUntil = performance.now() + 250;
      if (!options.fromScroll) deck.scrollTo({ top: topOf(current), left: 0, behavior: 'instant' });
      history.replaceState(null, '', `${location.pathname}${location.search}#slide-${current + 1}`);
      mark();
      if (options.animate !== false) playPage();
    }
    function next() {
      cancel();
      if (enabled && steps[current] < maximum[current]) {
        steps[current]++;
        apply(current);
        records[current].filter(record => record.step === steps[current]).forEach(animate);
        accents[current].filter(accent => accent.step === steps[current]).forEach(playAccent);
        mark();
      } else if (current < slides.length - 1) goTo(current + 1);
    }
    function previous() {
      cancel();
      if (enabled && steps[current] > 0) { steps[current]--; apply(current); mark(); }
      else if (current > 0) goTo(current - 1, { complete: true });
    }
    function replay() { if (enabled) goTo(current); }
    function setEnabled(value) {
      cancel();
      enabled = Boolean(value);
      if (enabled) steps[current] = 0;
      slides.forEach((_, index) => apply(index));
      mark();
      if (enabled) playPage();
    }
    function hashIndex() {
      const match = location.hash.match(/^#(?:slide-)?(\d+)$/);
      return match ? Math.max(0, Math.min(slides.length - 1, Number(match[1]) - 1)) : null;
    }
    function refreshLayout() {
      measuring = true;
      const job = layoutTail.then(async () => {
        if (failed) return;
        await window.__autoFitText?.();
        await window.__layoutGuard?.();
        await frame();
        await frame();
      });
      layoutTail = job;
      return job.finally(() => { if (layoutTail === job) measuring = false; });
    }
    root.classList.add('hsm-ready');
    deck.classList.add('hsm-managed');
    slides.forEach((slide, index) => { slide.classList.add('hsm-slide'); stages[index].classList.add('hsm-stage'); });
    await refreshLayout();
    slides.forEach((_, index) => apply(index));
    goTo(hashIndex() ?? 0);

    // No DOM control panel, menu, progress rail, tooltip or reserved footer is created.
    on(window, 'keydown', event => {
      const target = event.target instanceof Element ? event.target : null;
      if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey || target?.closest(interactive)) return;
      const key = event.key;
      let action;
      if (['ArrowRight', 'ArrowDown', ' ', 'Spacebar'].includes(key)) action = () => event.shiftKey ? goTo(current + 1) : next();
      else if (['ArrowLeft', 'ArrowUp'].includes(key)) action = () => event.shiftKey ? goTo(current - 1) : previous();
      else if (key === 'PageDown') action = () => goTo(current + 1);
      else if (key === 'PageUp') action = () => goTo(current - 1);
      else if (key === 'Home') action = () => goTo(0);
      else if (key === 'End') action = () => goTo(slides.length - 1);
      else if (key.toLowerCase() === 'r') action = replay;
      else if (key.toLowerCase() === 'm') action = () => { explicit = true; setEnabled(!enabled); };
      else if (key.toLowerCase() === 'f') action = () => {
        if (!root.requestFullscreen) return;
        const promise = document.fullscreenElement ? document.exitFullscreen() : root.requestFullscreen();
        promise.catch(error => console.warn('Fullscreen unavailable:', error.message));
      };
      else return;
      event.preventDefault();
      event.stopImmediatePropagation();
      action();
    }, true);
    on(deck, 'pointerdown', event => { pointerStart = [event.clientX, event.clientY]; moved = false; }, { passive: true });
    on(deck, 'pointermove', event => { if (pointerStart && Math.hypot(event.clientX - pointerStart[0], event.clientY - pointerStart[1]) > 8) moved = true; }, { passive: true });
    on(deck, 'click', event => {
      const target = event.target instanceof Element ? event.target : null;
      const selecting = getSelection()?.toString().length > 0;
      if (event.defaultPrevented || event.button !== 0 || event.altKey || event.ctrlKey || event.metaKey || moved || selecting || target?.closest(interactive)) return;
      if (event.shiftKey) previous(); else next();
    });
    function syncScroll() {
      if (printing || failed) return;
      const remaining = ignoreScrollUntil - performance.now();
      if (remaining > 0) { scrollTimer = setTimeout(guard(syncScroll), Math.ceil(remaining) + 1); return; }
      if (measuring) { layoutTail.then(guard(syncScroll), fallback); return; }
      const top = deck.getBoundingClientRect().top;
      const distances = slides.map(slide => Math.abs(slide.getBoundingClientRect().top - top));
      const nearest = distances.indexOf(Math.min(...distances));
      if (nearest !== current) goTo(nearest, { fromScroll: true });
    }
    on(deck, 'scroll', () => {
      clearTimeout(scrollTimer);
      scrollTimer = setTimeout(guard(syncScroll), 130);
    }, { passive: true });
    on(window, 'hashchange', () => { const index = hashIndex(); if (index !== null) goTo(index); });
    on(document, 'visibilitychange', () => { if (document.hidden) cancel(); });
    on(media, 'change', () => { if (!explicit) setEnabled(!media.matches); });
    on(window, 'resize', () => {
      cancel();
      records.flat().forEach(record => { record.el.classList.remove('hsm-hidden'); record.el.removeAttribute('aria-hidden'); });
      ignoreScrollUntil = performance.now() + 400;
      const revision = ++layoutRevision;
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(guard(async () => {
        await refreshLayout();
        if (failed || revision !== layoutRevision) return;
        slides.forEach((_, index) => apply(index));
        ignoreScrollUntil = performance.now() + 250;
        deck.scrollTo({ top: topOf(current), behavior: 'instant' });
      }), 80);
    });
    on(window, 'beforeprint', () => { printing = true; cancel(); slides.forEach((_, index) => apply(index)); mark(); });
    on(window, 'afterprint', () => { printing = false; slides.forEach((_, index) => apply(index)); mark(); });
    window.HTMLSlidesMotion = Object.freeze({
      goTo: (page, options = {}) => { if (!Number.isInteger(page) || page < 1 || page > slides.length) throw new RangeError('Page must be within this deck'); return guard(goTo)(page - 1, options); },
      next: guard(next), previous: guard(previous), replay: guard(replay),
      setEnabled: guard(value => { explicit = true; setEnabled(value); }),
      get state() { return { page: current + 1, step: enabled ? steps[current] : maximum[current], beats: maximum[current], totalPages: slides.length, enabled, running: running.size,
        hidden: records[current].filter(record => record.el.classList.contains('hsm-hidden')).length,
        highlights: accents[current].filter(accent => accent.el.classList.contains('hsm-mark')).length }; },
    });
    root.dataset.hsmReady = 'true';
    dispatchEvent(new Event('hsm:ready'));
  }
  boot().catch(fallback);
})();
