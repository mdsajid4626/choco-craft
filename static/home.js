/**
 * Choco Craft - Home Showcase Enhanced Interactivity
 */
(() => {
  const spectrumProductMap = [
    { id: 1, name: '65% Grand Cru Nacional', price: '₹3,200' },
    { id: 2, name: '74% Madagascar Sambirano', price: '₹3,550' },
    { id: 3, name: '85% Wild Amazonian Criollo', price: '₹3,900' },
    { id: 4, name: 'Obsidian Truffle Vault', price: '₹5,800' }
  ];

  window.initHomeShowcase = function() {
    if (!document.getElementById('spectrum')) return;

    const map = {
      home: '/',
      collections: '/shop',
      'single-origin': '#single-origin',
      'the-tasting-box': '#collections',
      'our-ateliers': '#our-ateliers',
      gifting: '#gifting',
      cart: '/cart',
      wishlist: '/wishlist',
      'customer-care': '/shop',
      'shipping-returns': '/shop',
      'cacao-sourcing': '#our-ateliers',
      faq: '/shop',
      'privacy-policy': '/shop',
      'terms-of-service': '/shop',
      'cookie-preferences': '/shop'
    };

    document.querySelectorAll('[data-path]').forEach(link => {
      const path = map[link.dataset.path];
      if (path) link.href = path;
    });

    let activeSpectrumIndex = 0;

    // Spectrum tabs click bindings
    document.querySelectorAll('.spectrum-tab').forEach((tab, index) => {
      tab.addEventListener('click', () => {
        activeSpectrumIndex = index;
        const product = spectrumProductMap[index] || spectrumProductMap[0];
        const quickAddBtn = document.getElementById('quick-add-btn') || document.querySelector('#spectrum button span:last-child');
        if (quickAddBtn) {
          const textSpan = quickAddBtn.tagName === 'SPAN' ? quickAddBtn : quickAddBtn.querySelector('span:last-child');
          if (textSpan) textSpan.textContent = `Quick Add (${product.price})`;
        }
      });
    });

    // Quick Add button in Spectrum section
    const spectrumQuickAddBtn = document.querySelector('#spectrum button:has(.material-symbols-outlined)') || document.getElementById('quick-add-btn');
    if (spectrumQuickAddBtn && !spectrumQuickAddBtn.dataset.bound) {
      spectrumQuickAddBtn.id = 'quick-add-btn';
      spectrumQuickAddBtn.dataset.bound = '1';
      spectrumQuickAddBtn.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        const product = spectrumProductMap[activeSpectrumIndex] || spectrumProductMap[0];
        if (window.addToCart) {
          window.addToCart(product.id, 1, product.name);
        } else {
          window.location.assign('/cart');
        }
      });
    }

    // Wishlist button bindings
    document.querySelectorAll('[data-wishlist-toggle]').forEach(btn => {
      if (btn.dataset.bound) return;
      btn.dataset.bound = '1';
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        const pid = parseInt(btn.dataset.wishlistToggle, 10);
        if (window.toggleWishlist && pid) {
          window.toggleWishlist(pid, btn);
        }
      });
    });

    // Bento Card action buttons
    document.querySelectorAll('main button').forEach(button => {
      if (button.dataset.bound || button.id === 'quick-add-btn' || button.classList.contains('spectrum-tab')) return;
      const text = button.textContent.trim().toLowerCase();

      if (text.includes('curate custom flight')) {
        button.dataset.bound = '1';
        button.addEventListener('click', (e) => {
          e.preventDefault();
          if (window.addToCart) window.addToCart(5, 1, 'The Grand Écrin Bonbonnière');
        });
      } else if (text === 'add to bag' && !button.closest('form')) {
        button.dataset.bound = '1';
        button.addEventListener('click', (e) => {
          e.preventDefault();
          if (window.addToCart) window.addToCart(4, 1, 'Obsidian Truffle Vault');
        });
      } else if (text.includes('acquire') && !button.closest('form')) {
        button.dataset.bound = '1';
        button.addEventListener('click', (e) => {
          e.preventDefault();
          if (window.addToCart) window.addToCart(6, 1, 'Single-Estate Tablets Flight');
        });
      } else if (text.includes('engage gifting concierge')) {
        button.dataset.bound = '1';
        button.addEventListener('click', (e) => {
          e.preventDefault();
          if (window.showToast) {
            window.showToast('Bespoke monogram seal noted. Explore collections to reserve.', 'Browse Shop', '/shop');
          }
        });
      }
    });

    // Interactive Monogram Wax Seal selector in Gifting section
    const giftingSealWrap = document.querySelector('#gifting .flex.gap-2');
    if (giftingSealWrap && !giftingSealWrap.dataset.bound) {
      giftingSealWrap.dataset.bound = '1';
      giftingSealWrap.querySelectorAll('button').forEach(btn => {
        btn.addEventListener('click', () => {
          giftingSealWrap.querySelectorAll('button').forEach(b => {
            b.className = b.textContent.includes('Custom')
              ? 'px-3 rounded-full bg-surface-container-high text-on-surface-variant font-label-sm text-label-sm uppercase hover:text-cream-truffle transition-all'
              : 'w-10 h-10 rounded-full bg-surface-container-high text-cream-truffle font-bold font-headline-sm flex items-center justify-center hover:bg-surface-bright transition-all';
          });
          if (!btn.textContent.includes('Custom')) {
            btn.className = 'w-10 h-10 rounded-full bg-caramel-glow text-obsidian-base font-bold font-headline-sm flex items-center justify-center shadow-lg transition-all';
          } else {
            btn.className = 'px-3 rounded-full bg-caramel-glow text-obsidian-base font-label-sm text-label-sm font-bold uppercase shadow-lg transition-all';
          }
        });
      });
    }

    // Newsletter subscription
    const footerForm = document.querySelector('footer form');
    if (footerForm && !footerForm.dataset.bound) {
      footerForm.dataset.bound = '1';
      footerForm.action = '/subscribe';
      footerForm.method = 'post';
      const emailInput = footerForm.querySelector('input');
      const submitBtn = footerForm.querySelector('button');
      if (emailInput) emailInput.name = 'email';
      if (submitBtn) submitBtn.type = 'submit';

      footerForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const email = emailInput ? emailInput.value.trim() : '';
        if (!email || !email.includes('@')) {
          if (window.showToast) window.showToast('Please enter a valid correspondence email.', null, null, true);
          return;
        }
        const meta = document.querySelector('meta[name="csrf-token"]');
        const csrfToken = meta ? meta.content : '';
        const formData = new FormData();
        formData.append('email', email);
        formData.append('csrf_token', csrfToken);

        try {
          const res = await fetch('/subscribe', { method: 'POST', body: formData, credentials: 'same-origin' });
          if (res.ok || res.redirected) {
            if (emailInput) emailInput.value = '';
            if (window.showToast) window.showToast('Welcome to the Choco Craft Private Tasting Club.');
          }
        } catch (err) {
          footerForm.submit();
        }
      });
    }

    // Render live database products (so newly added owner products appear on Home too)
    const liveWrap = document.getElementById('live-atelier-catalog');
    const liveGrid = document.getElementById('live-atelier-grid');
    if (liveWrap && liveGrid && !liveGrid.dataset.loaded) {
      liveGrid.dataset.loaded = '1';
      const esc = (str) => String(str || '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
      fetch('/api/products', { credentials: 'same-origin' })
        .then(r => r.json())
        .then(products => {
          if (!Array.isArray(products) || !products.length) return;
          const wlIds = (window.__CHOCO_STATE__ && window.__CHOCO_STATE__.wishlist_ids) || [];
          liveGrid.innerHTML = products.map(p => {
            const saved = wlIds.includes(p.id);
            const img = esc(p.image_url || 'https://images.unsplash.com/photo-1549007994-cb92caebd54b?auto=format&fit=crop&w=900&q=80');
            return `
              <article class="group bg-surface-cocoa rounded-2xl overflow-hidden shadow-2xl border border-border-glass transition-all duration-300 hover:-translate-y-1 hover:border-primary/40 flex flex-col justify-between">
                <div class="relative h-48 overflow-hidden bg-surface-container-lowest">
                  <img src="${img}" alt="${esc(p.name)}" class="w-full h-full object-cover transition-transform duration-700 group-hover:scale-105">
                  <span class="absolute top-3 left-3 px-2.5 py-1 rounded bg-surface-cocoa-elevated/90 backdrop-blur-md text-primary font-label-sm text-[11px] uppercase tracking-wider font-bold border border-primary/20">${esc(p.cacao_percent)}% CACAO</span>
                  ${p.stock ? '' : '<div class="absolute inset-0 bg-obsidian-base/80 flex items-center justify-center"><span class="px-3 py-1 rounded-full bg-error-container text-on-error-container font-label-sm text-xs uppercase font-bold">Sold Out</span></div>'}
                </div>
                <div class="p-space-lg flex flex-col justify-between flex-1">
                  <div>
                    <span class="font-label-sm text-[11px] text-primary uppercase tracking-wider block mb-1">${esc(p.origin)}</span>
                    <h4 class="font-headline-md text-headline-md text-cream-truffle group-hover:text-primary transition-colors mb-2">
                      <a href="/product/${esc(p.slug)}">${esc(p.name)}</a>
                    </h4>
                    <p class="font-body-sm text-body-sm text-on-surface-variant line-clamp-2 mb-space-md">${esc(p.description)}</p>
                  </div>
                  <div class="pt-space-sm border-t border-border-glass flex items-center justify-between gap-2">
                    <span class="font-headline-md text-cream-truffle font-bold">${esc(p.price_formatted)}</span>
                    <div class="flex items-center gap-2">
                      <button type="button" data-wishlist-toggle="${p.id}" onclick="window.toggleWishlist && window.toggleWishlist(${p.id}, this)" class="p-2 rounded-lg bg-surface-container-high hover:bg-surface-container-highest transition-colors ${saved ? 'text-primary' : 'text-outline hover:text-primary'}" title="Save to Wishlist">
                        <span class="material-symbols-outlined text-[18px]" style="font-variation-settings: 'FILL' ${saved ? 1 : 0};">${saved ? 'favorite' : 'favorite_border'}</span>
                      </button>
                      ${p.stock ? `<button type="button" data-live-add="${p.id}" data-live-name="${esc(p.name)}" class="px-4 py-2 rounded-lg bg-primary-container text-on-primary-container font-label-sm text-xs uppercase tracking-wider hover:bg-secondary-container transition-all font-semibold">Add to Bag</button>` : '<span class="text-xs uppercase text-outline">Sold Out</span>'}
                    </div>
                  </div>
                </div>
              </article>
            `;
          }).join('');
          liveWrap.classList.remove('hidden');

          liveGrid.querySelectorAll('[data-live-add]').forEach(btn => {
            btn.addEventListener('click', (e) => {
              e.preventDefault();
              if (window.addToCart) window.addToCart(btn.dataset.liveAdd, 1, btn.dataset.liveName);
            });
          });
        })
        .catch(() => {});
    }

    // Sync live session state
    if (window.__CHOCO_STATE__ && window.applySessionState) {
      window.applySessionState(window.__CHOCO_STATE__);
    } else {
      fetch('/api/session', { credentials: 'same-origin' })
        .then(r => r.json())
        .then(state => {
          if (window.applySessionState) window.applySessionState(state);
        })
        .catch(() => {});
    }
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => window.initHomeShowcase());
  } else {
    window.initHomeShowcase();
  }
})();
