(() => {
  'use strict';

  const STORAGE_KEY = 'lpg_ny_cart_v1';
  const CURRENCY_FMT = new Intl.NumberFormat('ru-RU');

  const state = {
    catalog: null,
    cart: loadCart(),
    activeCategory: getInitialCategory(),
    activeDetailId: null,
    lastFocusEl: null,
    snowEnabled: !window.matchMedia('(prefers-reduced-motion: reduce)').matches,
    toastTimer: null,
    cartCloseTimer: null,
    detailCloseTimer: null,
  };

  const tg = window.Telegram && window.Telegram.WebApp ? window.Telegram.WebApp : null;
  const isMiniApp = Boolean(tg && tg.initData && tg.initData.length > 0);

  if (tg) {
    try {
      tg.ready();
      tg.expand();
    } catch (_) {
      /* ignore outside Telegram */
    }
  }

  function loadCart() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return [];
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed.filter((id) => typeof id === 'string') : [];
    } catch (_) {
      return [];
    }
  }

  function saveCart() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state.cart));
    } catch (_) {
      /* storage unavailable */
    }
  }

  function getInitialCategory() {
    const params = new URLSearchParams(window.location.search);
    return params.get('cat') || 'agents';
  }

  function formatRub(amount) {
    return `${CURRENCY_FMT.format(amount)}\u00A0₽`;
  }

  function calcDiscountPct(base, sale) {
    if (!base || base <= sale) return 0;
    return Math.round(((base - sale) / base) * 100);
  }

  function pluralSkills(count) {
    const mod10 = count % 10;
    const mod100 = count % 100;
    if (mod10 === 1 && mod100 !== 11) return `${count}\u00A0продукт`;
    if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return `${count}\u00A0продукта`;
    return `${count}\u00A0продуктов`;
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function checkIconSvg() {
    return `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M5 12.5L9.5 17L19 7.5" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
  }

  /* ========================================================================
     Architectural Mechanism Plates (Product-Specific Real Visuals)
     ======================================================================== */
  function renderFlagshipPlate(product) {
    if (product.id === 'voice-studio-2') {
      const bars = [26, 48, 72, 92, 66, 84, 38, 12, 12, 58, 88, 96, 70, 52, 78, 14, 14, 62, 90, 74, 44, 68, 86, 40];
      return `
        <div class="plate-frame" aria-hidden="true">
          <div class="plate-head">
            <span translate="no">127.0.0.1:8766 · VoxCPM2</span>
            <span class="plate-status">Локально · ПК</span>
          </div>

          <div class="plate-accent-line">
            Редактор ударений: <span class="stress-mark">з+амок</span> → <span class="stress-mark">зам+ок</span> · RUAccent
          </div>

          <div class="wave-bars">
            ${bars
              .map(
                (h) =>
                  `<span class="${h <= 15 ? 'is-pause' : ''}" style="height:${h}%"></span>`
              )
              .join('')}
          </div>

          <div class="plate-tags">
            <span class="plate-tag is-gold">Demucs + DPDFNet 48 кГц</span>
            <span class="plate-tag">Сверка faster-whisper</span>
            <span class="plate-tag">Паузы micro / semantic</span>
            <span class="plate-tag">WAV + MP3</span>
          </div>

          <p class="plate-caption">Клонирование голоса по 10–30 сек речи, точечные дубли и очередь сценариев на вашем ПК.</p>
        </div>
      `;
    }

    if (product.id === 'clip-director') {
      const modules = [
        ['Director Core 2.0', 'Паспорт и физика'],
        ['Драматург', 'Арка и конфликт'],
        ['Visual Art', 'Карточка VISUAL-16'],
        ['Экшен', 'Камера и ритм'],
        ['Реклама', 'ABCD и предметка'],
        ['Монтаж', 'J/L-cut и приёмка'],
      ];
      return `
        <div class="plate-frame" aria-hidden="true">
          <div class="plate-head">
            <span translate="no">Clip Director v0.1.14 · 9 модулей</span>
            <span class="plate-status">Quality Gate: PASS</span>
          </div>

          <div class="director-modules">
            ${modules
              .map(
                ([name, sub]) =>
                  `<div class="dir-mod"><strong>${escapeHtml(name)}</strong>${escapeHtml(sub)}</div>`
              )
              .join('')}
          </div>

          <div class="plate-tags" translate="no">
            <span class="plate-tag is-gold">Kling</span>
            <span class="plate-tag is-gold">Veo</span>
            <span class="plate-tag">Seedance</span>
            <span class="plate-tag">Wan</span>
            <span class="plate-tag">MiniMax</span>
            <span class="plate-tag">Omni Flash</span>
            <span class="plate-tag">MAGI-2</span>
          </div>

          <p class="plate-caption">Двойная проверка промптов, изоляция проектов, защита логотипов/QR и 7 профилей генераторов.</p>
        </div>
      `;
    }

    return '';
  }

  function renderToolPlate(product) {
    if (product.id === 'baku-blender-ai') {
      return `
        <div class="tool-plate" aria-hidden="true">
          <div class="tool-plate-top">
            <span translate="no">Anomaly Baku · Psychoscript</span>
            <span>MCP / CLI</span>
          </div>
          <div class="tool-plate-cmd" translate="no">$ ba mcp --session lab-studio</div>
          <div class="tool-plate-flow">
            <span class="tool-plate-node">3D-сцена</span>
            <span>→</span>
            <span class="tool-plate-node is-accent">Снимок состояния</span>
            <span>→</span>
            <span class="tool-plate-node">Откат ошибок</span>
          </div>
        </div>
      `;
    }

    if (product.id === 'growth-teardown') {
      return `
        <div class="tool-plate" aria-hidden="true">
          <div class="tool-plate-top">
            <span translate="no">Growth Teardown</span>
            <span>3 300+ источников</span>
          </div>
          <div class="tool-plate-cmd">Трафик за 2 года · Реклама · Запуски</div>
          <div class="tool-plate-flow">
            <span class="tool-plate-node">Конкуренты</span>
            <span>→</span>
            <span class="tool-plate-node is-accent">5 стратегий роста</span>
            <span>→</span>
            <span class="tool-plate-node">1 000 кр./мес</span>
          </div>
        </div>
      `;
    }

    if (product.id === 'juice-1-design') {
      return `
        <div class="tool-plate" aria-hidden="true">
          <div class="tool-plate-top">
            <span translate="no">Juice-1 · Slop Off</span>
            <span>MCP + HTML</span>
          </div>
          <div class="tool-plate-cmd">Бриф → Концепция дизайна → HTML-код</div>
          <div class="tool-plate-flow">
            <span class="tool-plate-node">Playground</span>
            <span>→</span>
            <span class="tool-plate-node is-accent">Claude Code / Codex</span>
            <span>→</span>
            <span class="tool-plate-node">Интерфейс</span>
          </div>
        </div>
      `;
    }

    if (product.id === 'voice-studio-2') {
      return `
        <div class="tool-plate" aria-hidden="true">
          <div class="tool-plate-top">
            <span translate="no">VoxCPM2 + Shtorm-RU</span>
            <span>Флагман</span>
          </div>
          <div class="tool-plate-cmd">Локальная озвучка и клонирование голоса</div>
          <div class="tool-plate-flow">
            <span class="tool-plate-node is-accent">RUAccent</span>
            <span>→</span>
            <span class="tool-plate-node">DPDFNet 48 кГц</span>
            <span>→</span>
            <span class="tool-plate-node">WAV / MP3</span>
          </div>
        </div>
      `;
    }

    return `
      <div class="tool-plate" aria-hidden="true">
        <div class="tool-plate-top">
          <span translate="no">Director Core 2.0</span>
          <span>9 модулей</span>
        </div>
        <div class="tool-plate-cmd">Трек → Сценарий → Промпты → Монтаж</div>
        <div class="tool-plate-flow">
          <span class="tool-plate-node is-accent">VISUAL-16</span>
          <span>→</span>
          <span class="tool-plate-node">7 видеомоделей</span>
          <span>→</span>
          <span class="tool-plate-node">Quality Gate</span>
        </div>
      </div>
    `;
  }

  /* ========================================================================
     Cart Actions
     ======================================================================== */
  function isInCart(productId) {
    return state.cart.includes(productId);
  }

  function toggleCartItem(productId) {
    const product = getProduct(productId);
    if (!product) return;

    if (isInCart(productId)) {
      state.cart = state.cart.filter((id) => id !== productId);
      saveCart();
      updateAllUI();
      showToast(`Убрано из корзины: ${product.title}`, false);
    } else {
      state.cart.push(productId);
      saveCart();
      updateAllUI();
      showToast(`Добавлено: ${product.title} (${formatRub(product.price)})`, true);
    }
  }

  function addAllToCart(openAfter = true) {
    if (!state.catalog) return;
    state.cart = state.catalog.products.map((p) => p.id);
    saveCart();
    updateAllUI();
    if (openAfter) {
      openCartDrawer();
    } else {
      showToast('Все 5 продуктов добавлены в корзину', true);
    }
  }

  function removeFromCart(productId) {
    state.cart = state.cart.filter((id) => id !== productId);
    saveCart();
    updateAllUI();
  }

  function getProduct(id) {
    if (!state.catalog) return null;
    return state.catalog.products.find((p) => p.id === id) || null;
  }

  function getCartProducts() {
    if (!state.catalog) return [];
    return state.cart.map((id) => getProduct(id)).filter(Boolean);
  }

  function buildOrderCodePayload(items) {
    if (!state.catalog) return '';
    if (items.length === state.catalog.products.length) return 'pack_all';
    if (items.length === 1) return `buy_${items[0].code}`;
    return `cart_${items.map((i) => i.code).join('-')}`;
  }

  function buildTelegramCheckoutUrl(items) {
    const bot = state.catalog?.shop?.botUsername || '';
    if (!bot || bot === 'YOUR_BOT_USERNAME') return null;
    const cleanBot = bot.replace(/^@/, '');
    const payload = buildOrderCodePayload(items);
    return `https://t.me/${cleanBot}?start=${encodeURIComponent(payload)}`;
  }

  function buildPlainOrderText(items) {
    const total = items.reduce((sum, item) => sum + item.price, 0);
    const lines = [
      'Заказ — Лаборатория Павла Галкина (Новогодняя акция):',
      ...items.map((item, idx) => `${idx + 1}. ${item.title} — ${item.price} ₽`),
      `Итого: ${total} ₽`,
    ];
    return lines.join('\n');
  }

  /* ========================================================================
     Rendering Sections
     ======================================================================== */
  function renderHeroQuickList() {
    const el = document.getElementById('heroQuickList');
    if (!el || !state.catalog) return;

    el.innerHTML = state.catalog.products
      .map((product) => {
        const added = isInCart(product.id);
        return `
          <div class="quick-row">
            <div class="quick-row-info">
              <span class="quick-row-title">${escapeHtml(product.title)}</span>
              <span class="quick-row-meta">${escapeHtml(product.categoryLabel)}</span>
            </div>
            <button
              type="button"
              class="quick-toggle ${added ? 'in-cart' : ''}"
              data-toggle-cart="${escapeHtml(product.id)}"
              aria-pressed="${added}"
            >
              ${added ? 'В корзине ✓' : `+ ${formatRub(product.price)}`}
            </button>
          </div>
        `;
      })
      .join('');
  }

  function renderFlagships() {
    const container = document.getElementById('flagshipStack');
    if (!container || !state.catalog) return;

    const flagships = state.catalog.products.filter((p) => p.tier === 'flagship');

    container.innerHTML = flagships
      .map((product, index) => {
        const added = isInCart(product.id);
        const pct = calcDiscountPct(product.basePrice, product.price);
        return `
          <article class="flagship-card ${index % 2 === 1 ? 'is-reversed' : ''}">
            <div class="flagship-visual">
              ${renderFlagshipPlate(product)}
            </div>

            <div class="flagship-content">
              <div>
                <div class="product-meta-row">
                  <span class="category-tag">${escapeHtml(product.categoryLabel)}</span>
                  <span class="discount-tag">−${pct}% до 31.12</span>
                </div>

                <h3>${escapeHtml(product.title)}</h3>
                <p class="product-summary">${escapeHtml(product.shortDesc)}</p>

                <ul class="product-bullets">
                  ${product.highlights
                    .slice(0, 4)
                    .map((item) => `<li>${checkIconSvg()}<span>${escapeHtml(item)}</span></li>`)
                    .join('')}
                </ul>

                <div class="compat-row">
                  ${product.compatibility
                    .map((c) => `<span class="compat-chip" translate="no">${escapeHtml(c)}</span>`)
                    .join('')}
                </div>
              </div>

              <div class="product-buy-row">
                <div class="price-block">
                  <span class="price-now">${formatRub(product.price)}</span>
                  <span class="price-old">${formatRub(product.basePrice)}</span>
                </div>

                <div class="action-pair">
                  <button
                    type="button"
                    class="btn btn-ghost"
                    data-open-detail="${escapeHtml(product.id)}"
                  >
                    Что внутри архива
                  </button>
                  <button
                    type="button"
                    class="btn ${added ? 'btn-added' : 'btn-primary'}"
                    data-toggle-cart="${escapeHtml(product.id)}"
                    aria-pressed="${added}"
                  >
                    ${added ? 'В корзине ✓' : `В корзину · ${formatRub(product.price)}`}
                  </button>
                </div>
              </div>
            </div>
          </article>
        `;
      })
      .join('');
  }

  function renderFilterBar() {
    const bar = document.getElementById('filterBar');
    if (!bar || !state.catalog) return;

    bar.innerHTML = state.catalog.categories
      .map((cat) => {
        const active = state.activeCategory === cat.id;
        return `
          <button
            type="button"
            role="tab"
            class="filter-pill"
            aria-selected="${active}"
            data-filter="${escapeHtml(cat.id)}"
          >
            ${escapeHtml(cat.label)}
          </button>
        `;
      })
      .join('');
  }

  function getFilteredProducts() {
    if (!state.catalog) return [];
    const products = state.catalog.products;
    if (state.activeCategory === 'all') return products;
    if (state.activeCategory === 'flagship') return products.filter((p) => p.tier === 'flagship');
    return products.filter((p) => p.category === state.activeCategory);
  }

  function renderCatalogGrid() {
    const grid = document.getElementById('catalogGrid');
    if (!grid || !state.catalog) return;

    const list = getFilteredProducts();
    if (!list.length) {
      grid.innerHTML = `<p>В этой категории пока нет продуктов.</p>`;
      return;
    }

    grid.innerHTML = list
      .map((product) => {
        const added = isInCart(product.id);
        const pct = calcDiscountPct(product.basePrice, product.price);
        return `
          <article class="catalog-card">
            ${renderToolPlate(product)}

            <div class="catalog-card-body">
              <div class="product-meta-row is-flush">
                <span class="category-tag">${escapeHtml(product.categoryLabel)}</span>
                <span class="discount-tag">−${pct}%</span>
              </div>

              <h3>${escapeHtml(product.title)}</h3>
              <p class="catalog-card-desc">${escapeHtml(product.shortDesc)}</p>
              <p class="catalog-card-outcome">${escapeHtml(product.outcome)}</p>

              <div class="catalog-card-foot">
                <div class="card-price-line">
                  <div class="price-block">
                    <span class="price-now">${formatRub(product.price)}</span>
                    <span class="price-old">${formatRub(product.basePrice)}</span>
                  </div>
                  <span class="compat-chip">${escapeHtml(product.compatibility[0] || '')}</span>
                </div>

                <div class="card-actions">
                  <button
                    type="button"
                    class="btn btn-card-sm ${added ? 'btn-added' : 'btn-ink'}"
                    data-toggle-cart="${escapeHtml(product.id)}"
                    aria-pressed="${added}"
                  >
                    ${added ? 'В корзине ✓' : 'В корзину'}
                  </button>
                  <button
                    type="button"
                    class="btn btn-card-sm btn-ghost"
                    data-open-detail="${escapeHtml(product.id)}"
                    aria-label="Состав пакета: ${escapeHtml(product.title)}"
                  >
                    Состав
                  </button>
                </div>
              </div>
            </div>
          </article>
        `;
      })
      .join('');
  }

  function renderBundle() {
    if (!state.catalog) return;
    const listEl = document.getElementById('bundleList');
    const baseEl = document.getElementById('bundleBaseTotal');
    const savingsEl = document.getElementById('bundleSavings');
    const saleEl = document.getElementById('bundleSaleTotal');
    const buyBtn = document.getElementById('bundleBuyBtn');

    const products = state.catalog.products;
    const baseTotal = products.reduce((s, p) => s + p.basePrice, 0);
    const saleTotal = products.reduce((s, p) => s + p.price, 0);
    const saved = baseTotal - saleTotal;
    const pct = calcDiscountPct(baseTotal, saleTotal);

    if (listEl) {
      listEl.innerHTML = products
        .map((p) => `<li>${checkIconSvg()}<span>${escapeHtml(p.title)}</span></li>`)
        .join('');
    }
    if (baseEl) baseEl.textContent = formatRub(baseTotal);
    if (savingsEl) savingsEl.textContent = `−${formatRub(saved)} (−${pct}%)`;
    if (saleEl) saleEl.textContent = formatRub(saleTotal);
    if (buyBtn) {
      const allInCart = state.cart.length === products.length;
      buyBtn.textContent = allInCart
        ? `Все 5 в корзине · Перейти к оплате`
        : `Добавить все ${products.length} в корзину · ${formatRub(saleTotal)}`;
    }
  }

  function renderCartCounters() {
    const items = getCartProducts();
    const count = items.length;
    const total = items.reduce((s, i) => s + i.price, 0);

    const badge = document.getElementById('headerCartCount');
    if (badge) {
      badge.textContent = String(count);
      badge.classList.toggle('is-empty', count === 0);
    }

    const mobileBar = document.getElementById('mobileCartBar');
    const mobileCount = document.getElementById('mobileCartCountText');
    const mobileTotal = document.getElementById('mobileCartTotalText');

    if (mobileBar && mobileCount && mobileTotal) {
      mobileBar.hidden = count === 0;
      document.body.classList.toggle('has-cart-bar', count > 0);
      mobileCount.textContent = pluralSkills(count);
      mobileTotal.textContent = formatRub(total);
    }

    if (isMiniApp && tg && tg.MainButton) {
      if (count > 0) {
        tg.MainButton.setText(`Оформить заказ · ${total} ₽`);
        tg.MainButton.show();
      } else {
        tg.MainButton.hide();
      }
    }
  }

  function renderCartDrawer() {
    const body = document.getElementById('cartBody');
    const footer = document.getElementById('cartFooter');
    if (!body || !footer || !state.catalog) return;

    const items = getCartProducts();
    const allProducts = state.catalog.products;

    if (!items.length) {
      body.innerHTML = `
        <div class="cart-empty">
          <p>Корзина пока пуста. Выберите нужные скиллы по&nbsp;150&nbsp;₽ или заберите весь новогодний комплект сразу.</p>
          <button type="button" class="btn btn-primary btn-block" id="cartEmptyAddAllBtn">
            Добавить все 5 продуктов · 750&nbsp;₽
          </button>
        </div>
      `;
      footer.innerHTML = '';
      const addAllBtn = document.getElementById('cartEmptyAddAllBtn');
      if (addAllBtn) {
        addAllBtn.addEventListener('click', () => addAllToCart(false));
      }
      return;
    }

    const saleTotal = items.reduce((s, i) => s + i.price, 0);
    const baseTotal = items.reduce((s, i) => s + i.basePrice, 0);
    const saved = baseTotal - saleTotal;
    const missingCount = allProducts.length - items.length;
    const checkoutUrl = buildTelegramCheckoutUrl(items);

    body.innerHTML = `
      <ul class="cart-list">
        ${items
          .map(
            (item) => `
          <li class="cart-item">
            <div>
              <p class="cart-item-title">${escapeHtml(item.title)}</p>
              <p class="cart-item-meta">${escapeHtml(item.formatLabel)}</p>
            </div>
            <div class="cart-item-right">
              <span class="cart-item-price">${formatRub(item.price)}</span>
              <button type="button" class="cart-remove" data-remove-cart="${escapeHtml(item.id)}">Убрать</button>
            </div>
          </li>
        `
          )
          .join('')}
      </ul>

      ${
        missingCount > 0
          ? `
        <div class="cart-upsell">
          <p>Можно добрать ещё ${pluralSkills(missingCount)} по&nbsp;150&nbsp;₽ и получить всю коллекцию Лаборатории в одном заказе.</p>
          <button type="button" class="btn btn-ink btn-card-sm" id="cartUpsellAllBtn">
            Добавить оставшиеся (+${formatRub(missingCount * state.catalog.shop.salePrice)})
          </button>
        </div>
      `
          : ''
      }
    `;

    let checkoutHtml = '';
    if (isMiniApp) {
      checkoutHtml = `
        <button type="button" class="btn btn-primary btn-block" id="checkoutMiniAppBtn">
          Оформить в Telegram · ${formatRub(saleTotal)}
        </button>
      `;
    } else if (checkoutUrl) {
      checkoutHtml = `
        <a class="btn btn-primary btn-block" href="${escapeHtml(checkoutUrl)}" target="_blank" rel="noopener noreferrer">
          Перейти в Telegram-бота · ${formatRub(saleTotal)}
        </a>
      `;
    } else {
      const orderText = buildPlainOrderText(items);
      checkoutHtml = `
        <button type="button" class="btn btn-primary btn-block" id="copyOrderBtn">
          Скопировать заказ · ${formatRub(saleTotal)}
        </button>
        <div class="bot-fallback-box">
          Бот подключается: скопируйте готовый заказ и отправьте его в Лабораторию <a href="${escapeHtml(state.catalog.shop.telegramChannel)}" target="_blank" rel="noopener noreferrer" translate="no">${escapeHtml(state.catalog.shop.telegramChannelHandle)}</a>.
          <pre id="orderTextPreview">${escapeHtml(orderText)}</pre>
        </div>
      `;
    }

    footer.innerHTML = `
      <div class="cart-totals">
        <div class="cart-total-row">
          <span>Базовая стоимость</span>
          <span><s>${formatRub(baseTotal)}</s></span>
        </div>
        <div class="cart-total-row">
          <span>Новогодняя выгода</span>
          <span>−${formatRub(saved)}</span>
        </div>
        <div class="cart-total-row is-final">
          <span>Итого (${pluralSkills(items.length)})</span>
          <strong>${formatRub(saleTotal)}</strong>
        </div>
      </div>
      ${checkoutHtml}
      <p class="cart-helper">После подтверждения оплаты бот сразу отправит <span translate="no">ZIP</span>-архивы и инструкции прямо в чат.</p>
    `;

    const upsellBtn = document.getElementById('cartUpsellAllBtn');
    if (upsellBtn) upsellBtn.addEventListener('click', () => addAllToCart(false));

    const miniAppBtn = document.getElementById('checkoutMiniAppBtn');
    if (miniAppBtn) miniAppBtn.addEventListener('click', sendMiniAppOrder);

    const copyBtn = document.getElementById('copyOrderBtn');
    if (copyBtn) {
      copyBtn.addEventListener('click', async () => {
        try {
          await navigator.clipboard.writeText(buildPlainOrderText(items));
          copyBtn.textContent = 'Заказ скопирован ✓';
          showToast('Текст заказа скопирован в буфер обмена', false);
        } catch (_) {
          showToast('Выделите текст заказа вручную в окне ниже', false);
        }
      });
    }
  }

  function sendMiniAppOrder() {
    if (!isMiniApp || !tg) return;
    const items = getCartProducts();
    if (!items.length) return;
    const payload = {
      action: 'checkout',
      codes: items.map((i) => i.code),
      ids: items.map((i) => i.id),
      total: items.reduce((s, i) => s + i.price, 0),
    };
    tg.sendData(JSON.stringify(payload));
  }

  if (isMiniApp && tg && tg.MainButton) {
    tg.MainButton.onClick(sendMiniAppOrder);
  }

  /* ========================================================================
     Detail Sheet ("Что внутри архива")
     ======================================================================== */
  function openDetailSheet(productId, triggerEl) {
    const product = getProduct(productId);
    if (!product) return;

    clearTimeout(state.detailCloseTimer);
    state.activeDetailId = productId;
    state.lastFocusEl = triggerEl || document.activeElement;

    renderDetailSheet(product);

    const overlay = document.getElementById('detailOverlay');
    const sheet = document.getElementById('detailSheet');
    overlay.hidden = false;
    sheet.hidden = false;
    document.body.classList.add('scroll-locked');

    requestAnimationFrame(() => {
      overlay.classList.add('is-open');
      sheet.classList.add('is-open');
      const closeBtn = document.getElementById('detailCloseBtn');
      if (closeBtn) closeBtn.focus();
    });
  }

  function renderDetailSheet(product) {
    const titleEl = document.getElementById('detailTitle');
    const bodyEl = document.getElementById('detailBody');
    const footerEl = document.getElementById('detailFooter');
    if (!titleEl || !bodyEl || !footerEl) return;

    const added = isInCart(product.id);
    titleEl.textContent = product.title;

    bodyEl.innerHTML = `
      <p class="sheet-lead">${escapeHtml(product.shortDesc)}</p>

      <div class="sheet-section">
        <h3>Что делает на практике</h3>
        <ul class="sheet-list">
          ${product.highlights
            .map((h) => `<li>${checkIconSvg()}<span>${escapeHtml(h)}</span></li>`)
            .join('')}
        </ul>
      </div>

      <div class="sheet-section">
        <h3>Состав <span translate="no">ZIP</span>-архива</h3>
        <ul class="sheet-list">
          ${product.inside
            .map((file) => `<li>${checkIconSvg()}<span>${escapeHtml(file)}</span></li>`)
            .join('')}
        </ul>
      </div>

      <div class="sheet-section">
        <h3>Совместимость</h3>
        <div class="compat-row is-flush">
          ${product.compatibility
            .map((c) => `<span class="compat-chip" translate="no">${escapeHtml(c)}</span>`)
            .join('')}
        </div>
      </div>

      ${
        product.sourceUrl
          ? `
        <div class="sheet-section">
          <h3>Первоисточник инструмента</h3>
          <a class="sheet-source-link" href="${escapeHtml(product.sourceUrl)}" target="_blank" rel="noopener noreferrer">
            ${escapeHtml(product.sourceUrl)}
          </a>
        </div>
      `
          : ''
      }
    `;

    footerEl.innerHTML = `
      <div class="product-buy-row is-flush">
        <div class="price-block">
          <span class="price-now">${formatRub(product.price)}</span>
          <span class="price-old">${formatRub(product.basePrice)}</span>
        </div>
        <button
          type="button"
          class="btn ${added ? 'btn-added' : 'btn-primary'}"
          data-toggle-cart="${escapeHtml(product.id)}"
        >
          ${added ? 'В корзине ✓' : `Добавить в корзину · ${formatRub(product.price)}`}
        </button>
      </div>
    `;
  }

  function closeDetailSheet() {
    const overlay = document.getElementById('detailOverlay');
    const sheet = document.getElementById('detailSheet');
    if (sheet.hidden) return;

    overlay.classList.remove('is-open');
    sheet.classList.remove('is-open');
    state.activeDetailId = null;

    clearTimeout(state.detailCloseTimer);
    state.detailCloseTimer = setTimeout(() => {
      overlay.hidden = true;
      sheet.hidden = true;
      if (document.getElementById('cartDrawer').hidden) {
        document.body.classList.remove('scroll-locked');
      }
      if (state.lastFocusEl && typeof state.lastFocusEl.focus === 'function') {
        state.lastFocusEl.focus();
      }
    }, 240);
  }

  /* ========================================================================
     Cart Drawer Open / Close
     ======================================================================== */
  function openCartDrawer(triggerEl) {
    closeDetailSheet();
    clearTimeout(state.cartCloseTimer);
    state.lastFocusEl = triggerEl || document.activeElement;
    renderCartDrawer();

    const overlay = document.getElementById('cartOverlay');
    const drawer = document.getElementById('cartDrawer');
    const trigger = document.getElementById('headerCartBtn');
    overlay.hidden = false;
    drawer.hidden = false;
    document.body.classList.add('scroll-locked');
    if (trigger) trigger.setAttribute('aria-expanded', 'true');

    requestAnimationFrame(() => {
      overlay.classList.add('is-open');
      drawer.classList.add('is-open');
      const closeBtn = document.getElementById('cartCloseBtn');
      if (closeBtn) closeBtn.focus();
    });
  }

  function closeCartDrawer() {
    const overlay = document.getElementById('cartOverlay');
    const drawer = document.getElementById('cartDrawer');
    const trigger = document.getElementById('headerCartBtn');
    if (drawer.hidden) return;

    overlay.classList.remove('is-open');
    drawer.classList.remove('is-open');
    if (trigger) trigger.setAttribute('aria-expanded', 'false');

    clearTimeout(state.cartCloseTimer);
    state.cartCloseTimer = setTimeout(() => {
      overlay.hidden = true;
      drawer.hidden = true;
      document.body.classList.remove('scroll-locked');
      if (state.lastFocusEl && typeof state.lastFocusEl.focus === 'function') {
        state.lastFocusEl.focus();
      }
    }, 240);
  }

  /* ========================================================================
     Toast
     ======================================================================== */
  function showToast(message, showCartLink) {
    const toast = document.getElementById('toast');
    const text = document.getElementById('toastText');
    const btn = document.getElementById('toastActionBtn');
    if (!toast || !text || !btn) return;

    text.textContent = message;
    btn.hidden = !showCartLink;
    toast.hidden = false;

    clearTimeout(state.toastTimer);
    requestAnimationFrame(() => toast.classList.add('is-visible'));

    state.toastTimer = setTimeout(() => {
      toast.classList.remove('is-visible');
      setTimeout(() => {
        toast.hidden = true;
      }, 220);
    }, 2800);
  }

  /* ========================================================================
     Countdown Timer (Honest MSK Deadline)
     ======================================================================== */
  function startCountdown(deadlineIso) {
    const targetMs = Date.parse(deadlineIso);
    if (Number.isNaN(targetMs)) return;

    const dEl = document.getElementById('cdDays');
    const hEl = document.getElementById('cdHours');
    const mEl = document.getElementById('cdMins');
    const sEl = document.getElementById('cdSecs');
    const labelEl = document.querySelector('.ticket-label');
    const subEl = document.querySelector('.ticket-sub');
    const pad = (n) => String(n).padStart(2, '0');
    let timerId = null;

    function tick() {
      const diff = Math.max(0, targetMs - Date.now());
      const days = Math.floor(diff / 86400000);
      const hours = Math.floor((diff % 86400000) / 3600000);
      const mins = Math.floor((diff % 3600000) / 60000);
      const secs = Math.floor((diff % 60000) / 1000);

      if (dEl) dEl.textContent = pad(days);
      if (hEl) hEl.textContent = pad(hours);
      if (mEl) mEl.textContent = pad(mins);
      if (sEl) sEl.textContent = pad(secs);

      if (diff === 0) {
        if (labelEl) labelEl.textContent = 'Новогодняя акция завершилась';
        if (subEl) subEl.textContent = 'Актуальные цены и условия — в Telegram-боте';
        if (timerId) clearInterval(timerId);
      }
    }

    tick();
    timerId = setInterval(tick, 1000);
  }

  /* ========================================================================
     Subtle Authored Hero Winter Particles (Respects Reduced Motion & Pause)
     ======================================================================== */
  function initHeroSnow() {
    const canvas = document.getElementById('heroSnow');
    const toggleBtn = document.getElementById('snowToggle');
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const particles = [];
    let rafId = null;
    let width = 0;
    let height = 0;

    function resize() {
      const rect = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = rect.width;
      height = rect.height;
      canvas.width = Math.max(1, Math.floor(width * dpr));
      canvas.height = Math.max(1, Math.floor(height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    function seedParticles() {
      particles.length = 0;
      const count = width < 720 ? 18 : 34;
      for (let i = 0; i < count; i++) {
        const isGold = i % 4 === 0;
        particles.push({
          x: Math.random() * width,
          y: Math.random() * height,
          r: isGold ? 1.6 + Math.random() * 1.4 : 1.0 + Math.random() * 1.5,
          vy: 0.22 + Math.random() * 0.42,
          vx: (Math.random() - 0.5) * 0.22,
          phase: Math.random() * Math.PI * 2,
          alpha: isGold ? 0.38 : 0.24,
          color: isGold ? '216, 178, 106' : '246, 241, 231',
        });
      }
    }

    function drawFrame() {
      if (!state.snowEnabled || document.hidden) {
        rafId = null;
        return;
      }
      ctx.clearRect(0, 0, width, height);
      for (const p of particles) {
        p.phase += 0.012;
        p.y += p.vy;
        p.x += p.vx + Math.sin(p.phase) * 0.16;
        if (p.y > height + 8) {
          p.y = -8;
          p.x = Math.random() * width;
        }
        if (p.x > width + 8) p.x = -8;
        if (p.x < -8) p.x = width + 8;

        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${p.color}, ${p.alpha})`;
        ctx.fill();
      }
      rafId = requestAnimationFrame(drawFrame);
    }

    function syncSnowState() {
      if (toggleBtn) {
        toggleBtn.setAttribute('aria-pressed', String(state.snowEnabled));
        toggleBtn.setAttribute(
          'aria-label',
          state.snowEnabled ? 'Приостановить новогодний снег' : 'Включить новогодний снег'
        );
      }
      if (state.snowEnabled) {
        if (!rafId) rafId = requestAnimationFrame(drawFrame);
      } else {
        if (rafId) {
          cancelAnimationFrame(rafId);
          rafId = null;
        }
        ctx.clearRect(0, 0, width, height);
      }
    }

    resize();
    seedParticles();
    syncSnowState();

    window.addEventListener('resize', () => {
      resize();
      seedParticles();
    });

    document.addEventListener('visibilitychange', () => {
      if (!document.hidden && state.snowEnabled && !rafId) {
        rafId = requestAnimationFrame(drawFrame);
      }
    });

    if (toggleBtn) {
      toggleBtn.addEventListener('click', () => {
        state.snowEnabled = !state.snowEnabled;
        syncSnowState();
      });
    }
  }

  /* ========================================================================
     Update All & Event Delegation
     ======================================================================== */
  function updateAllUI() {
    renderHeroQuickList();
    renderFlagships();
    renderFilterBar();
    renderCatalogGrid();
    renderBundle();
    renderCartCounters();

    if (!document.getElementById('cartDrawer').hidden) {
      renderCartDrawer();
    }
    if (state.activeDetailId) {
      const p = getProduct(state.activeDetailId);
      if (p) renderDetailSheet(p);
    }
  }

  function bindGlobalEvents() {
    document.addEventListener('click', (e) => {
      const toggleBtn = e.target.closest('[data-toggle-cart]');
      if (toggleBtn) {
        toggleCartItem(toggleBtn.getAttribute('data-toggle-cart'));
        return;
      }

      const removeBtn = e.target.closest('[data-remove-cart]');
      if (removeBtn) {
        removeFromCart(removeBtn.getAttribute('data-remove-cart'));
        return;
      }

      const detailBtn = e.target.closest('[data-open-detail]');
      if (detailBtn) {
        openDetailSheet(detailBtn.getAttribute('data-open-detail'), detailBtn);
        return;
      }

      const filterBtn = e.target.closest('[data-filter]');
      if (filterBtn) {
        const nextCat = filterBtn.getAttribute('data-filter');
        state.activeCategory = nextCat;
        const url = new URL(window.location.href);
        if (nextCat === 'agents') url.searchParams.delete('cat');
        else url.searchParams.set('cat', nextCat);
        window.history.replaceState({}, '', url);
        renderFilterBar();
        renderCatalogGrid();
      }
    });

    const headerCartBtn = document.getElementById('headerCartBtn');
    const mobileCartBtn = document.getElementById('mobileCartBtn');
    const ticketOpenCartBtn = document.getElementById('ticketOpenCartBtn');
    const toastActionBtn = document.getElementById('toastActionBtn');
    const cartCloseBtn = document.getElementById('cartCloseBtn');
    const cartOverlay = document.getElementById('cartOverlay');
    const detailCloseBtn = document.getElementById('detailCloseBtn');
    const detailOverlay = document.getElementById('detailOverlay');
    const heroBuyAllBtn = document.getElementById('heroBuyAllBtn');
    const bundleBuyBtn = document.getElementById('bundleBuyBtn');
    const copySiteUrlBtn = document.getElementById('copySiteUrlBtn');
    const filterBar = document.getElementById('filterBar');

    if (headerCartBtn) headerCartBtn.addEventListener('click', () => openCartDrawer(headerCartBtn));
    if (mobileCartBtn) mobileCartBtn.addEventListener('click', () => openCartDrawer(mobileCartBtn));
    if (ticketOpenCartBtn) ticketOpenCartBtn.addEventListener('click', () => openCartDrawer(ticketOpenCartBtn));
    if (toastActionBtn) toastActionBtn.addEventListener('click', () => openCartDrawer(toastActionBtn));
    if (cartCloseBtn) cartCloseBtn.addEventListener('click', closeCartDrawer);
    if (cartOverlay) cartOverlay.addEventListener('click', closeCartDrawer);
    if (detailCloseBtn) detailCloseBtn.addEventListener('click', closeDetailSheet);
    if (detailOverlay) detailOverlay.addEventListener('click', closeDetailSheet);
    if (heroBuyAllBtn) heroBuyAllBtn.addEventListener('click', () => addAllToCart(true));
    if (bundleBuyBtn) bundleBuyBtn.addEventListener('click', () => addAllToCart(true));

    if (copySiteUrlBtn) {
      copySiteUrlBtn.addEventListener('click', async () => {
        const shareUrl = state.catalog?.shop?.siteUrl || window.location.href;
        try {
          await navigator.clipboard.writeText(shareUrl);
          showToast('Ссылка на новогоднюю витрину скопирована', false);
        } catch (_) {
          showToast('Скопируйте адрес из строки браузера', false);
        }
      });
    }

    if (filterBar) {
      filterBar.addEventListener('keydown', (e) => {
        if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
        const tabs = Array.from(filterBar.querySelectorAll('[role="tab"]'));
        const idx = tabs.indexOf(document.activeElement);
        if (idx === -1) return;
        e.preventDefault();
        const nextIdx = e.key === 'ArrowRight' ? (idx + 1) % tabs.length : (idx - 1 + tabs.length) % tabs.length;
        tabs[nextIdx].focus();
        tabs[nextIdx].click();
      });
    }

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') {
        closeDetailSheet();
        closeCartDrawer();
      }
    });
  }

  async function init() {
    bindGlobalEvents();
    initHeroSnow();

    try {
      const res = await fetch('data/catalog.json', { cache: 'no-cache' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      state.catalog = await res.json();
    } catch (err) {
      if (window.__LPG_CATALOG__) {
        state.catalog = window.__LPG_CATALOG__;
      } else {
        const grid = document.getElementById('catalogGrid');
        if (grid) {
          grid.innerHTML = `<p>Не удалось загрузить каталог. Обновите страницу.</p>`;
        }
        return;
      }
    }

    // Валидируем категорию из URL и сохранённую корзину
    const validCats = new Set((state.catalog.categories || []).map((c) => c.id));
    if (!validCats.has(state.activeCategory)) {
      state.activeCategory = 'agents';
    }
    const validIds = new Set(state.catalog.products.map((p) => p.id));
    state.cart = state.cart.filter((id) => validIds.has(id));
    saveCart();

    startCountdown(state.catalog.shop.promoDeadline);
    updateAllUI();
  }

  document.addEventListener('DOMContentLoaded', init);
})();
