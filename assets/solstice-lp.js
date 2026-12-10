/* Winter Solstice menu landing page (sections/solstice-lp-*.liquid).
   - [data-slp-add]: adds the variants in data-items to the cart through /cart/add.js and opens the
     cart drawer, the same way the guide's planner does.
   - [data-slp-total]: filled with the live total of the whole-menu button.
   - Reveal, the omega bars, the mercury ruler and the per serving / per 100 g toggle.
   - [data-slp-from]/[data-slp-until]: shows a block only inside its window (ISO times).
   No prices or numbers are typed here: everything is read from the markup Liquid wrote. */
(function () {
  if (window.__slpInit) return;
  window.__slpInit = true;

  var money = function (cents) {
    try {
      return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', minimumFractionDigits: cents % 100 ? 2 : 0 }).format(cents / 100);
    } catch (e) { return '$' + Math.round(cents / 100); }
  };

  /* ------------------------------------------------------------ cart */
  async function add(btn) {
    var items;
    try { items = JSON.parse(btn.getAttribute('data-items') || '[]'); } catch (e) { items = []; }
    if (!items.length) return;
    var base = ((window.theme && theme.routes && theme.routes.root_url) || '/').replace(/\/?$/, '/');
    var drawer = document.querySelector('cart-drawer');
    var sid = drawer && drawer.getAttribute('data-section-id');
    var label = btn.innerHTML;
    var msg = btn.parentElement && btn.parentElement.querySelector('[data-slp-msg]');
    btn.disabled = true; btn.textContent = 'Adding…'; if (msg) msg.hidden = true;
    try {
      var body = { items: items };
      if (sid) { body.sections = [sid]; body.sections_url = window.location.pathname; }
      var res = await fetch(base + 'cart/add.js', { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: JSON.stringify(body) });
      var j = await res.json().catch(function () { return null; });
      if (!res.ok || (j && j.status)) throw new Error((j && j.description) || 'We couldn’t add that. Please try again.');
      var cart = await (await fetch(base + 'cart.js', { headers: { Accept: 'application/json' } })).json();
      document.querySelectorAll('cart-count').forEach(function (el) { el.innerText = cart.item_count; el.hidden = cart.item_count === 0; });
      try { (window.dataLayer = window.dataLayer || []).push({ event: 'solstice_lp_add', source: btn.getAttribute('data-slp-source') || 'course', lines: items.length, value: cart.total_price / 100 }); } catch (e) {}
      btn.classList.add('is-added'); btn.textContent = 'Added';
      setTimeout(function () { btn.classList.remove('is-added'); btn.innerHTML = label; btn.disabled = false; }, 2200);
      if (drawer && typeof drawer.show === 'function') {
        if (sid && j && j.sections && window.theme && theme.pubsub && theme.pubsub.PUB_SUB_EVENTS) {
          theme.pubsub.publish(theme.pubsub.PUB_SUB_EVENTS.cartUpdate, { source: 'solstice-lp', cart: { sections: j.sections, item_count: cart.item_count } });
        } else {
          document.documentElement.dispatchEvent(new CustomEvent('cart:refresh', { bubbles: true, detail: { open: true } }));
        }
        drawer.show(btn);
      } else {
        window.location.href = base + 'cart';
      }
    } catch (e) {
      btn.innerHTML = label; btn.disabled = false;
      if (msg) { msg.textContent = e.message; msg.hidden = false; }
    }
  }
  document.addEventListener('click', function (e) {
    var btn = e.target.closest && e.target.closest('[data-slp-add]');
    if (!btn) return;
    e.preventDefault();
    add(btn);
  });

  function init() {
    /* live total of the whole menu, for the hero and the sticky bar */
    var all = document.querySelector('[data-slp-add][data-slp-source="whole-menu"]');
    if (all) {
      var cents = Number(all.getAttribute('data-total') || 0);
      document.querySelectorAll('[data-slp-total]').forEach(function (el) { el.textContent = cents ? '· ' + money(cents) : ''; });
      document.querySelectorAll('[data-slp-total-plain]').forEach(function (el) { el.textContent = cents ? money(cents) : ''; });
    }

    /* timed blocks */
    var now = Date.now();
    document.querySelectorAll('[data-slp-from], [data-slp-until]').forEach(function (el) {
      var from = Date.parse(el.getAttribute('data-slp-from') || '');
      var until = Date.parse(el.getAttribute('data-slp-until') || '');
      var on = (isNaN(from) || now >= from) && (isNaN(until) || now < until);
      if (/(\?|&)slp_preview=1/.test(location.search)) on = true;
      el.hidden = !on;
    });

    /* omega per serving / per 100 g */
    document.querySelectorAll('[data-slp-omega]').forEach(function (panel) {
      var btns = panel.querySelectorAll('[data-slp-basis]');
      function draw(basis) {
        var rows = panel.querySelectorAll('[data-slp-bar]');
        var max = 0;
        rows.forEach(function (r) { max = Math.max(max, Number(r.getAttribute('data-' + basis + '-total')) || 0); });
        rows.forEach(function (r) {
          var epa = Number(r.getAttribute('data-' + basis + '-epa')) || 0;
          var dha = Number(r.getAttribute('data-' + basis + '-dha')) || 0;
          var tot = Number(r.getAttribute('data-' + basis + '-total')) || 0;
          var fill = r.querySelector('.slp-bar__fill');
          var e = r.querySelector('.slp-bar__epa'), d = r.querySelector('.slp-bar__dha');
          var shown = panel.classList.contains('is-in') || !('IntersectionObserver' in window);
          fill.style.width = shown && max ? (tot / max * 100).toFixed(2) + '%' : '0';
          var parts = epa + dha || 1;
          e.style.width = (epa / parts * 100).toFixed(2) + '%';
          d.style.width = (dha / parts * 100).toFixed(2) + '%';
          r.querySelectorAll('[data-basis-text]').forEach(function (t) { t.hidden = t.getAttribute('data-basis-text') !== basis; });
        });
        btns.forEach(function (b) { b.setAttribute('aria-pressed', String(b.getAttribute('data-slp-basis') === basis)); });
        panel.setAttribute('data-basis', basis);
      }
      btns.forEach(function (b) { b.addEventListener('click', function () { draw(b.getAttribute('data-slp-basis')); }); });
      panel.__draw = function () { draw(panel.getAttribute('data-basis') || 'serving'); };
      panel.__draw();
    });

    /* mercury: place the magnified dots (0 to 0.1 ppm) */
    function placeHg(panel) {
      var shown = panel.classList.contains('is-in') || !('IntersectionObserver' in window);
      panel.querySelectorAll('[data-hg-ppm]').forEach(function (dot) {
        var v = Number(dot.getAttribute('data-hg-ppm')) || 0;
        var scale = Number(dot.getAttribute('data-hg-scale')) || 0.1;
        dot.style.left = shown ? Math.min(v / scale * 100, 100).toFixed(2) + '%' : '0';
      });
    }

    var targets = document.querySelectorAll('.slp [data-slp-reveal], [data-slp-omega], [data-slp-hg]');
    if ('IntersectionObserver' in window) {
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (en) {
          if (!en.isIntersecting) return;
          var el = en.target;
          el.classList.add('is-in');
          if (el.__draw) el.__draw();
          if (el.hasAttribute('data-slp-hg')) placeHg(el);
          io.unobserve(el);
        });
      }, { rootMargin: '0px 0px -12% 0px', threshold: 0.12 });
      targets.forEach(function (t) { io.observe(t); });
    } else {
      targets.forEach(function (t) { t.classList.add('is-in'); if (t.__draw) t.__draw(); if (t.hasAttribute('data-slp-hg')) placeHg(t); });
    }

    /* mobile sticky bar: on once the menu's own button has scrolled past, off near the footer */
    var sticky = document.querySelector('[data-slp-sticky]');
    var anchor = document.querySelector('[data-slp-sticky-after]');
    var stop = document.querySelector('[data-slp-sticky-stop]');
    if (sticky && anchor && 'IntersectionObserver' in window) {
      var past = false, atEnd = false;
      /* Same pattern as snippets/recipe-sticky-product.liquid: sit above the theme's mobile dock and
         lift the Gorgias chat button clear of the bar. */
      var set = function () {
        var on = past && !atEnd && window.innerWidth < 750;
        var dock = document.querySelector('mobile-dock'), dockH = 0;
        if (dock) {
          var r = dock.getBoundingClientRect();
          if (r.height && r.top < window.innerHeight && getComputedStyle(dock).visibility !== 'hidden') dockH = window.innerHeight - r.top;
        }
        sticky.style.setProperty('--slp-dock', dockH + 'px');
        sticky.classList.toggle('is-on', on);
        sticky.setAttribute('aria-hidden', String(!on));
        document.documentElement.classList.toggle('slp-sticky-on', on);
        var lift = 0, g = document.querySelector('#gorgias-chat-container #chat-button');
        if (on && g && g.offsetHeight) {
          var barTop = window.innerHeight - dockH - sticky.offsetHeight;
          lift = Math.max(0, g.offsetTop + g.offsetHeight - barTop + 8);
        }
        document.documentElement.style.setProperty('--slp-lift', lift + 'px');
      };
      new IntersectionObserver(function (en) { past = !en[0].isIntersecting && en[0].boundingClientRect.top < 0; set(); }).observe(anchor);
      if (stop) new IntersectionObserver(function (en) { atEnd = en[0].isIntersecting || en[0].boundingClientRect.top < 0; set(); }).observe(stop);
      var settle = 0;
      window.addEventListener('scroll', function () { clearTimeout(settle); settle = setTimeout(set, 300); }, { passive: true });
      window.addEventListener('resize', set);
    }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
