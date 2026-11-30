/**
 * Choco Craft - Smooth Page Navigation, View Transitions & E-Commerce Interactivity
 */
(() => {
  const pageCache = new Map();
  const CACHE_TTL_MS = 60 * 1000;
  const NO_CACHE_PREFIXES = ['/owner', '/login', '/register', '/logout', '/account', '/cart', '/checkout', '/wishlist', '/order/'];

  function shouldCachePath(pathname) {
    return !NO_CACHE_PREFIXES.some(prefix => pathname.startsWith(prefix));
  }

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    if (meta && meta.content) return meta.content;
    const input = document.querySelector('input[name="csrf_token"]');
    return input ? input.value : '';
  }

  // Top Luxury Progress Bar
  function getProgressBar() {
    let bar = document.getElementById('luxury-page-loader');
    if (!bar) {
      bar = document.createElement('div');
      bar.id = 'luxury-page-loader';
      bar.style.cssText = `
        position: fixed;
        top: 0;
        left: 0;
        height: 3px;
        width: 0%;
        background: linear-gradient(90deg, #ffc174, #f59e0b, #ffddb8);
        box-shadow: 0 0 10px rgba(245, 158, 11, 0.6);
        z-index: 99999;
        transition: width 0.25s ease-out, opacity 0.3s ease;
        pointer-events: none;
      `;
      document.body.appendChild(bar);
    }
    return bar;
  }

  function startProgressBar() {
    const bar = getProgressBar();
    bar.style.opacity = '1';
    bar.style.width = '25%';
    setTimeout(() => { if (bar.style.opacity === '1') bar.style.width = '75%'; }, 100);
  }

  function finishProgressBar() {
    const bar = getProgressBar();
    bar.style.width = '100%';
    setTimeout(() => {
      bar.style.opacity = '0';
      setTimeout(() => { bar.style.width = '0%'; }, 300);
    }, 150);
  }

  // Toast Notification System
  function getToastContainer() {
    let container = document.getElementById('luxury-toast-container');
    if (!container) {
      container = document.createElement('div');
      container.id = 'luxury-toast-container';
      container.className = 'fixed bottom-6 right-6 z-[99999] flex flex-col gap-3 pointer-events-none max-w-sm w-full px-4 sm:px-0';
      document.body.appendChild(container);
    }
    return container;
  }

  window.showToast = function(message, actionText = null, actionUrl = null, isError = false) {
    const container = getToastContainer();
    const toast = document.createElement('div');
    const borderCol = isError ? 'border-[#ffb4ab]/40' : 'border-[#ffc174]/35';
    const iconCol = isError ? 'text-[#ffb4ab]' : 'text-[#ffc174]';
    const iconName = isError ? 'error' : 'check_circle';

    toast.className = `pointer-events-auto bg-[#222328]/95 backdrop-blur-xl border ${borderCol} text-[#FDFBF7] px-4 py-3.5 rounded-xl shadow-[0_10px_30px_rgba(0,0,0,0.8)] flex items-center justify-between gap-3 text-sm transition-all duration-300 transform translate-y-4 opacity-0`;

    let actionHtml = '';
    if (actionText && actionUrl) {
      actionHtml = `<a href="${actionUrl}" class="px-3 py-1 rounded bg-[#f59e0b] text-[#2a1700] font-semibold text-xs tracking-wider uppercase hover:bg-[#ffc174] transition-colors whitespace-nowrap">${actionText}</a>`;
    }

    toast.innerHTML = `
      <div class="flex items-center gap-2.5">
        <span class="material-symbols-outlined ${iconCol} text-[20px]">${iconName}</span>
        <span class="font-sans leading-snug">${message}</span>
      </div>
      ${actionHtml}
    `;

    container.appendChild(toast);

    requestAnimationFrame(() => {
      toast.classList.remove('translate-y-4', 'opacity-0');
      toast.classList.add('translate-y-0', 'opacity-100');
    });

    setTimeout(() => {
      toast.classList.remove('translate-y-0', 'opacity-100');
      toast.classList.add('translate-y-4', 'opacity-0');
      setTimeout(() => toast.remove(), 350);
    }, 4000);
  };

  window.updateCartBadges = function(count) {
    document.querySelectorAll('.cart-count-badge, [data-cart-count], a[data-path="cart"] .w-5').forEach(badge => {
      badge.textContent = count;
      badge.classList.add('scale-125');
      setTimeout(() => badge.classList.remove('scale-125'), 300);
    });
  };

  window.updateWishlistBadges = function(count, wishlistIds = null) {
    document.querySelectorAll('.wishlist-count-badge').forEach(badge => {
      badge.textContent = count;
      badge.classList.add('scale-125');
      setTimeout(() => badge.classList.remove('scale-125'), 300);
    });
    if (Array.isArray(wishlistIds)) {
      document.querySelectorAll('[data-wishlist-toggle]').forEach(btn => {
        const pid = parseInt(btn.dataset.wishlistToggle, 10);
        const icon = btn.querySelector('.material-symbols-outlined');
        const saved = wishlistIds.includes(pid);
        if (icon) {
          icon.textContent = saved ? 'favorite' : 'favorite_border';
          icon.style.fontVariationSettings = saved ? "'FILL' 1" : "'FILL' 0";
        }
        btn.classList.toggle('text-primary', saved);
      });
    }
  };

  window.applySessionState = function(state) {
    if (!state) return;
    window.__CHOCO_STATE__ = state;
    if (typeof state.cart_count === 'number') {
      window.updateCartBadges(state.cart_count);
    }
    if (typeof state.wishlist_count === 'number') {
      window.updateWishlistBadges(state.wishlist_count, state.wishlist_ids);
    }
    // Sync header customer link
    const accLink = document.getElementById('header-account-link');
    const mobAccLink = document.getElementById('mobile-account-link');
    if (accLink) {
      if (state.user) {
        const firstName = (state.user.full_name || 'Account').split(' ')[0];
        const initial = firstName.charAt(0).toUpperCase();
        accLink.href = '/account';
        accLink.title = 'My Choco Craft Account';
        accLink.className = 'flex items-center gap-1.5 px-2.5 py-1.5 rounded-full bg-surface-container-high hover:bg-surface-container-highest border border-primary/30 text-cream-truffle text-xs font-medium transition-colors shrink-0 whitespace-nowrap';
        accLink.innerHTML = `<span class="w-5 h-5 rounded-full bg-primary text-on-primary flex items-center justify-center text-[10px] font-bold">${initial}</span><span class="max-w-[70px] truncate hidden sm:inline">${firstName}</span>`;
      } else {
        accLink.href = '/login';
        accLink.title = 'Customer Sign In';
        accLink.className = 'flex items-center gap-1 px-2.5 py-1.5 rounded-full bg-surface-container-high hover:border-primary/50 border border-border-glass text-cream-truffle hover:text-primary text-[11px] font-label-sm uppercase tracking-wider transition-colors shrink-0 whitespace-nowrap';
        accLink.innerHTML = `<span class="material-symbols-outlined text-[16px] text-primary">person</span><span>Sign In</span>`;
      }
    }
    if (mobAccLink) {
      if (state.user) {
        mobAccLink.href = '/account';
        mobAccLink.textContent = `My Account (${state.user.full_name.split(' ')[0]})`;
      } else {
        mobAccLink.href = '/login';
        mobAccLink.textContent = 'Customer Sign In / Register';
      }
    }
    // Sync header admin link
    const admLink = document.getElementById('header-admin-link');
    const mobAdmLink = document.getElementById('mobile-admin-link');
    if (admLink) {
      if (state.is_admin) {
        admLink.href = '/owner';
        admLink.title = 'Atelier Admin Dashboard';
        admLink.className = 'flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-primary text-on-primary font-label-sm text-[11px] font-bold uppercase tracking-wider hover:bg-primary-fixed transition-colors shadow shrink-0 whitespace-nowrap';
        admLink.innerHTML = `<span class="material-symbols-outlined text-[15px]">admin_panel_settings</span><span class="hidden md:inline">Admin</span>`;
      } else {
        admLink.href = '/owner/login';
        admLink.title = 'Admin Console';
        admLink.className = 'hidden sm:flex items-center justify-center w-8 h-8 rounded-lg bg-surface-container-low hover:bg-surface-container-high border border-border-glass text-outline hover:text-primary transition-colors shrink-0';
        admLink.innerHTML = `<span class="material-symbols-outlined text-[18px]">admin_panel_settings</span>`;
      }
    }
    if (mobAdmLink) {
      mobAdmLink.href = state.is_admin ? '/owner' : '/owner/login';
      mobAdmLink.textContent = state.is_admin ? 'Admin Dashboard' : 'Admin Console Sign In';
    }
  };

  // Async Add to Cart
  window.addToCart = async function(productId, quantity = 1, productName = '') {
    const csrfToken = getCsrfToken();
    const formData = new FormData();
    formData.append('csrf_token', csrfToken);
    formData.append('quantity', quantity);

    try {
      const response = await fetch(`/cart/add/${productId}`, {
        method: 'POST',
        body: formData,
        headers: { 'X-Requested-With': 'XMLHttpRequest' },
        credentials: 'same-origin'
      });

      const data = await response.json().catch(() => null);
      if (response.ok && data && data.ok) {
        window.updateCartBadges(data.count);
        pageCache.clear();
        const title = productName || 'Grand Cru Creation';
        window.showToast(data.message || `${title} added to your tasting bag.`, 'View Bag', '/cart');
      } else {
        const err = (data && data.error) ? data.error : 'Unable to add item right now.';
        window.showToast(err, null, null, true);
      }
    } catch (e) {
      window.location.assign('/cart');
    }
  };

  // Async Wishlist Toggle
  window.toggleWishlist = async function(productId, btnElement = null) {
    const csrfToken = getCsrfToken();
    const formData = new FormData();
    formData.append('csrf_token', csrfToken);

    try {
      const response = await fetch(`/wishlist/toggle/${productId}`, {
        method: 'POST',
        body: formData,
        headers: { 'X-Requested-With': 'XMLHttpRequest' },
        credentials: 'same-origin'
      });
      const data = await response.json().catch(() => null);
      if (response.ok && data && data.ok) {
        window.updateWishlistBadges(data.count, data.wishlist_ids);
        pageCache.clear();
        window.showToast(data.message, 'View Wishlist', '/wishlist');
      } else {
        window.showToast('Unable to update wishlist.', null, null, true);
      }
    } catch (e) {
      window.location.assign('/wishlist');
    }
  };

  function smoothScrollTo(elementId) {
    const el = document.getElementById(elementId);
    if (!el) return false;
    const headerHeight = 84;
    const top = el.getBoundingClientRect().top + window.pageYOffset - headerHeight;
    window.scrollTo({ top: Math.max(0, top), behavior: 'smooth' });
    return true;
  }

  function prefetchUrl(url) {
    if (!url) return;
    try {
      const parsed = new URL(url, window.location.origin);
      if (parsed.origin !== window.location.origin) return;
      if (!shouldCachePath(parsed.pathname)) return;
      const cacheKey = parsed.pathname + parsed.search;
      if (pageCache.has(cacheKey)) return;

      fetch(cacheKey, { credentials: 'same-origin' })
        .then(res => (res.ok && !res.redirected ? res.text() : null))
        .then(html => {
          if (html) pageCache.set(cacheKey, { html, timestamp: Date.now() });
        })
        .catch(() => {});
    } catch (err) {}
  }

  // Ensure home showcase scripts & WebGL shader re-initialize after SPA swap to '/'
  function activateMainScripts(curMain) {
    const scripts = curMain.querySelectorAll('script');
    scripts.forEach(oldScript => {
      if (oldScript.textContent.includes('shader-canvas-ANIMATION_2') && typeof window.__initHeroShader === 'function') {
        window.__initHeroShader();
        return;
      }
      if (oldScript.textContent.includes('spectrumData') && typeof window.setSpectrum === 'function') {
        return;
      }
      const newScript = document.createElement('script');
      if (oldScript.src) newScript.src = oldScript.src;
      else newScript.textContent = oldScript.textContent;
      oldScript.parentNode.replaceChild(newScript, oldScript);
    });

    if (typeof window.__initHeroShader === 'function') {
      window.__initHeroShader();
    }
    if (window.location.pathname === '/') {
      if (typeof window.initHomeShowcase === 'function') {
        window.initHomeShowcase();
      } else if (!document.querySelector('script[src*="/static/home.js"]')) {
        const s = document.createElement('script');
        s.src = '/static/home.js';
        s.onload = () => {
          if (typeof window.initHomeShowcase === 'function') window.initHomeShowcase();
        };
        document.head.appendChild(s);
      }
    }
  }

  async function navigateTo(targetUrl, pushToHistory = true) {
    const currentUrl = new URL(window.location.href);
    const destination = new URL(targetUrl, window.location.origin);

    // Same-page hash navigation
    if (destination.pathname === currentUrl.pathname && destination.search === currentUrl.search && destination.hash) {
      const hashId = destination.hash.substring(1);
      if (smoothScrollTo(hashId)) {
        if (pushToHistory) history.pushState(null, '', destination.href);
        updateActiveNavLinks(destination.pathname, destination.hash);
        closeMobileMenu();
        return;
      }
    }

    startProgressBar();

    let newHtml = null;
    let finalUrl = destination;
    const cacheKey = destination.pathname + destination.search;
    const canCache = shouldCachePath(destination.pathname);
    const cached = canCache ? pageCache.get(cacheKey) : null;

    if (cached && (Date.now() - cached.timestamp < CACHE_TTL_MS)) {
      newHtml = cached.html;
    } else {
      try {
        const response = await fetch(cacheKey, { credentials: 'same-origin' });
        if (!response.ok && response.status >= 500) {
          finishProgressBar();
          window.location.href = destination.href;
          return;
        }
        if (response.url) {
          finalUrl = new URL(response.url);
          if (destination.hash && !finalUrl.hash) {
            finalUrl.hash = destination.hash;
          }
        }
        newHtml = await response.text();
        if (response.ok && !response.redirected && shouldCachePath(finalUrl.pathname)) {
          pageCache.set(finalUrl.pathname + finalUrl.search, { html: newHtml, timestamp: Date.now() });
        }
      } catch (e) {
        finishProgressBar();
        window.location.href = destination.href;
        return;
      }
    }

    const parser = new DOMParser();
    const newDoc = parser.parseFromString(newHtml, 'text/html');

    const doSwap = () => {
      if (newDoc.title) document.title = newDoc.title;

      const newCsrf = newDoc.querySelector('meta[name="csrf-token"]');
      const curCsrf = document.querySelector('meta[name="csrf-token"]');
      if (newCsrf && curCsrf) curCsrf.content = newCsrf.content;

      const curMain = document.querySelector('main');
      const newMain = newDoc.querySelector('main');
      if (curMain && newMain) {
        curMain.innerHTML = newMain.innerHTML;
        curMain.className = newMain.className;
        activateMainScripts(curMain);
      } else {
        document.body.innerHTML = newDoc.body.innerHTML;
      }

      // Sync header auth/admin/count elements from the fetched document
      const newHeader = newDoc.querySelector('header');
      const curHeader = document.querySelector('header');
      if (newHeader && curHeader) {
        ['#header-account-link', '#header-admin-link', '#mobile-account-link', '#mobile-admin-link'].forEach(sel => {
          const n = newHeader.querySelector(sel);
          const c = curHeader.querySelector(sel);
          if (n && c) c.replaceWith(n.cloneNode(true));
        });
      }

      const newCartBadge = newDoc.querySelector('.cart-count-badge, a[data-path="cart"] .w-5');
      if (newCartBadge) window.updateCartBadges(newCartBadge.textContent.trim());

      const newWlBadge = newDoc.querySelector('.wishlist-count-badge');
      if (newWlBadge) window.updateWishlistBadges(newWlBadge.textContent.trim());

      updateActiveNavLinks(finalUrl.pathname, finalUrl.hash);

      const curFlashes = document.querySelector('#flash-container, .flashes');
      const newFlashes = newDoc.querySelector('#flash-container, .flashes');
      if (curFlashes && newFlashes) curFlashes.innerHTML = newFlashes.innerHTML;

      closeMobileMenu();
      initPageInteractions();
    };

    if (document.startViewTransition) {
      await document.startViewTransition(doSwap).finished;
    } else {
      const main = document.querySelector('main');
      if (main) {
        main.style.transition = 'opacity 0.15s ease, transform 0.15s ease';
        main.style.opacity = '0';
        main.style.transform = 'translateY(6px)';
        await new Promise(r => setTimeout(r, 150));
        doSwap();
        main.style.opacity = '1';
        main.style.transform = 'translateY(0)';
      } else {
        doSwap();
      }
    }

    if (pushToHistory) {
      history.pushState(null, '', finalUrl.href);
    }

    finishProgressBar();

    // Fetch live session state if returning to home showcase
    if (finalUrl.pathname === '/') {
      fetch('/api/session', { credentials: 'same-origin' })
        .then(r => r.json())
        .then(state => window.applySessionState(state))
        .catch(() => {});
    }

    if (finalUrl.hash) {
      const hashId = finalUrl.hash.substring(1);
      setTimeout(() => smoothScrollTo(hashId), 60);
    } else {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  }

  function closeMobileMenu() {
    const mobileMenu = document.getElementById('mobile-menu-dropdown');
    if (mobileMenu && !mobileMenu.classList.contains('hidden')) {
      mobileMenu.classList.remove('opacity-100', 'translate-y-0');
      mobileMenu.classList.add('opacity-0', '-translate-y-2');
      setTimeout(() => mobileMenu.classList.add('hidden'), 200);
    }
  }

  function updateActiveNavLinks(pathname, hash = '') {
    document.querySelectorAll('header nav a').forEach(a => {
      const href = a.getAttribute('href');
      const dataPath = a.dataset.path;
      let isActive = false;

      if (pathname === '/' && !hash) {
        isActive = (href === '/' || href === '#hero' || dataPath === 'home');
      } else if (pathname.startsWith('/shop') || pathname.startsWith('/product')) {
        isActive = (href === '/shop' || dataPath === 'collections');
      } else if (hash) {
        isActive = (href === hash || href === '/' + hash || href.endsWith(hash));
      }

      if (isActive) {
        a.classList.add('text-primary', 'font-semibold');
        a.classList.remove('text-on-surface-variant');
      } else {
        a.classList.remove('text-primary', 'font-semibold');
        a.classList.add('text-on-surface-variant');
      }
    });
  }

  function setupLinkInterception() {
    document.addEventListener('click', (event) => {
      const link = event.target.closest('a');
      if (!link) return;
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;

      const href = link.getAttribute('href');
      if (!href) return;
      if (link.target === '_blank' || link.hasAttribute('download') || href.startsWith('mailto:') || href.startsWith('tel:')) return;

      const url = new URL(href, window.location.origin);
      if (url.origin !== window.location.origin) return;

      event.preventDefault();
      navigateTo(url.href);
    });

    let prefetchTimeout = null;
    document.addEventListener('pointerover', (event) => {
      const link = event.target.closest('a');
      if (!link) return;
      const href = link.getAttribute('href');
      if (!href || href.startsWith('#') || link.target === '_blank') return;

      clearTimeout(prefetchTimeout);
      prefetchTimeout = setTimeout(() => prefetchUrl(href), 60);
    });

    // Handle AJAX Add to Cart forms
    document.addEventListener('submit', (e) => {
      const ajaxForm = e.target.closest('form[data-ajax-cart]');
      if (ajaxForm) {
        e.preventDefault();
        const productId = ajaxForm.dataset.productId;
        const productName = ajaxForm.dataset.productName;
        const qtyInput = ajaxForm.querySelector('input[name="quantity"]');
        const qty = qtyInput ? parseInt(qtyInput.value, 10) || 1 : 1;
        window.addToCart(productId, qty, productName);
        return;
      }
      // Clear page cache before any real form submission (login, checkout, cart update, admin)
      pageCache.clear();
    });

    window.addEventListener('popstate', () => {
      navigateTo(window.location.href, false);
    });
  }

  function initPageInteractions() {
    // Header search inputs
    document.querySelectorAll('header input[placeholder*="Search"]').forEach(input => {
      input.removeEventListener('keydown', input._searchHandler);
      input._searchHandler = (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          const query = input.value.trim();
          navigateTo(`/shop${query ? '?q=' + encodeURIComponent(query) : ''}`);
        }
      };
      input.addEventListener('keydown', input._searchHandler);
    });

    // Cmd/Ctrl + K focus search
    window.removeEventListener('keydown', window._cmdKHandler);
    window._cmdKHandler = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        const searchInput = document.querySelector('header input[placeholder*="Search"]');
        if (searchInput) {
          searchInput.focus();
          searchInput.select();
        }
      }
    };
    window.addEventListener('keydown', window._cmdKHandler);

    // Quantity Steppers
    document.querySelectorAll('[data-qty-plus]').forEach(btn => {
      btn.onclick = () => {
        const input = btn.parentElement.querySelector('input[type="number"]');
        if (input) {
          const max = parseInt(input.max, 10) || 99;
          const val = parseInt(input.value, 10) || 1;
          if (val < max) {
            input.value = val + 1;
            input.dispatchEvent(new Event('change', { bubbles: true }));
          }
        }
      };
    });

    document.querySelectorAll('[data-qty-minus]').forEach(btn => {
      btn.onclick = () => {
        const input = btn.parentElement.querySelector('input[type="number"]');
        if (input) {
          const min = parseInt(input.min, 10) || 0;
          const val = parseInt(input.value, 10) || 1;
          if (val > min) {
            input.value = val - 1;
            input.dispatchEvent(new Event('change', { bubbles: true }));
          }
        }
      };
    });

    // Mobile Menu Toggle
    const mobileMenuBtn = document.getElementById('mobile-menu-btn');
    const mobileMenu = document.getElementById('mobile-menu-dropdown');
    if (mobileMenuBtn && mobileMenu) {
      mobileMenuBtn.onclick = () => {
        const isHidden = mobileMenu.classList.contains('hidden');
        if (isHidden) {
          mobileMenu.classList.remove('hidden');
          setTimeout(() => {
            mobileMenu.classList.remove('opacity-0', '-translate-y-2');
            mobileMenu.classList.add('opacity-100', 'translate-y-0');
          }, 10);
        } else {
          closeMobileMenu();
        }
      };
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    setupLinkInterception();
    initPageInteractions();

    if (window.__CHOCO_STATE__) {
      window.applySessionState(window.__CHOCO_STATE__);
    }

    if (window.location.hash) {
      const hashId = window.location.hash.substring(1);
      setTimeout(() => smoothScrollTo(hashId), 150);
    }
  });
})();
