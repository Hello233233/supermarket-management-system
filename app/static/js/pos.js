(function () {
  const configElement = document.getElementById("pos-config");
  if (!configElement) {
    return;
  }

  const config = JSON.parse(configElement.textContent);
  const DRAFT_STORAGE_KEY = "supermarket.pos.draftCart.v1";
  const state = {
    cart: new Map(),
    member: null,
    scan: {
      busy: false,
      queue: [],
    },
  };

  let previewRequestId = 0;

  const elements = {
    productId: document.getElementById("product-id"),
    batchId: document.getElementById("batch-id"),
    memberPhone: document.getElementById("member-phone"),
    candidateList: document.querySelector("[data-candidate-list]"),
    cartBody: document.querySelector("[data-cart-body]"),
    cartStatus: document.querySelector("[data-cart-status]"),
    memberChip: document.querySelector("[data-member-chip]"),
    cartLines: document.querySelector("[data-cart-lines]"),
    cartQuantity: document.querySelector("[data-cart-quantity]"),
    cartTotal: document.querySelector("[data-cart-total]"),
    cartTotalLarge: document.querySelector("[data-cart-total-large]"),
    scanFeedback: document.querySelector("[data-scan-feedback]"),
    previewStatus: document.querySelector("[data-preview-status]"),
    previewTotal: document.querySelector("[data-preview-total]"),
    previewDiscount: document.querySelector("[data-preview-discount]"),
    previewActual: document.querySelector("[data-preview-actual]"),
    previewDetail: document.querySelector(".pos-preview-detail"),
    previewPromotions: document.querySelector("[data-preview-promotions]"),
  };

  async function requestJson(url, options = {}) {
    const response = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(payload.error || "请求失败。");
    }
    return payload;
  }

  function setStatus(message) {
    if (elements.cartStatus) {
      elements.cartStatus.textContent = message;
    }
  }

  function setScanFeedback(message, variant = "muted") {
    if (!elements.scanFeedback) {
      return;
    }
    const classByVariant = {
      muted: "small text-muted mt-2",
      working: "small text-primary mt-2",
      success: "small text-success mt-2",
      danger: "small text-danger mt-2",
    };
    elements.scanFeedback.className = classByVariant[variant] || classByVariant.muted;
    elements.scanFeedback.textContent = message;
  }

  function focusBatchInput() {
    if (!elements.batchId) {
      return;
    }
    window.setTimeout(() => elements.batchId.focus(), 0);
  }

  function toNumber(value) {
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : 0;
  }

  function toWholeStock(value) {
    return Math.floor(Math.max(0, toNumber(value)));
  }

  function toDraftQuantity(value) {
    const parsed = Number(value);
    return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
  }

  function normalizeBatchRecord(item, payload = {}) {
    return {
      batchId: item.batchId,
      productId: item.productId || payload.productId,
      productName: item.productName || payload.productName,
      unitPrice: item.retailPrice || payload.retailPrice,
      shelfStock: String(toWholeStock(item.shelfStock)),
      expiryDate: item.expiryDate,
      shelfLocation: item.shelfLocation,
    };
  }

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (character) => {
      const replacements = {
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
      };
      return replacements[character];
    });
  }

  function readDraftCart() {
    try {
      const rawRows = window.sessionStorage.getItem(DRAFT_STORAGE_KEY);
      if (!rawRows) {
        return [];
      }
      const rows = JSON.parse(rawRows);
      return Array.isArray(rows) ? rows : [];
    } catch (error) {
      return [];
    }
  }

  function saveDraftCart() {
    const rows = Array.from(state.cart.values()).map((item) => ({
      batchId: item.batchId,
      quantity: item.quantity,
    }));
    try {
      if (!rows.length) {
        window.sessionStorage.removeItem(DRAFT_STORAGE_KEY);
        return;
      }
      window.sessionStorage.setItem(DRAFT_STORAGE_KEY, JSON.stringify(rows));
    } catch (error) {
      // Storage can be blocked; checkout should remain usable without drafts.
    }
  }

  function clearDraftCart() {
    try {
      window.sessionStorage.removeItem(DRAFT_STORAGE_KEY);
    } catch (error) {
      // Ignore storage failures.
    }
  }

  async function restoreDraftCart() {
    const rows = readDraftCart();
    if (!rows.length) {
      return;
    }

    const restored = [];
    let skipped = 0;
    for (const row of rows) {
      const batchId = String(row.batchId || "").trim();
      const quantity = toDraftQuantity(row.quantity);
      if (!batchId || !Number.isInteger(quantity)) {
        skipped += 1;
        continue;
      }

      try {
        const payload = await fetchBatch(batchId);
        const batch = normalizeBatchRecord(payload);
        const shelfStock = toWholeStock(batch.shelfStock);
        if (shelfStock <= 0 || quantity > shelfStock) {
          skipped += 1;
          continue;
        }
        restored.push({
          ...batch,
          quantity: String(quantity),
          shelfStock: String(shelfStock),
        });
      } catch (error) {
        skipped += 1;
      }
    }

    state.cart.clear();
    restored.forEach((item) => state.cart.set(item.batchId, item));
    renderCart();
    if (restored.length) {
      saveDraftCart();
      setStatus(`已恢复 ${restored.length} 个草稿购物车批次。`);
    } else {
      clearDraftCart();
      setStatus("草稿购物车已失效，已清空。");
    }
    if (skipped > 0) {
      setScanFeedback(`有 ${skipped} 个草稿批次因不可售或库存不足未恢复。`, "danger");
    }
  }

  function updateSummary() {
    const rows = Array.from(state.cart.values());
    const totalQuantity = rows.reduce((sum, item) => sum + Number(item.quantity), 0);
    const totalAmount = rows.reduce(
      (sum, item) => sum + Number(item.quantity) * Number(item.unitPrice),
      0,
    );
    elements.cartLines.textContent = String(rows.length);
    elements.cartQuantity.textContent = String(totalQuantity);
    elements.cartTotal.textContent = totalAmount.toFixed(2);
    elements.cartTotalLarge.textContent = totalAmount.toFixed(2);
  }

  async function refreshPreview() {
    const requestId = ++previewRequestId;
    const rows = Array.from(state.cart.values());
    if (!rows.length) {
      if (elements.previewDetail) elements.previewDetail.style.display = "none";
      if (elements.previewPromotions) elements.previewPromotions.style.display = "none";
      if (elements.previewStatus) {
        elements.previewStatus.style.display = "";
        elements.previewStatus.textContent = "添加商品后计算优惠";
      }
      if (elements.previewTotal) elements.previewTotal.textContent = "0.00";
      if (elements.previewDiscount) elements.previewDiscount.textContent = "0.00";
      if (elements.previewActual) elements.previewActual.textContent = "0.00";
      return;
    }

    const items = rows.map(function (item) {
      return { batch_id: item.batchId, quantity: item.quantity };
    });

    try {
      const payload = await requestJson(config.previewUrl, {
        method: "POST",
        body: JSON.stringify({
          member_id: state.member ? state.member.memberId : null,
          items: items,
        }),
      });

      if (requestId !== previewRequestId) {
        return;
      }

      if (elements.previewStatus) elements.previewStatus.style.display = "none";
      if (elements.previewDetail) elements.previewDetail.style.display = "";
      if (elements.previewTotal) elements.previewTotal.textContent = payload.totals.totalAmount;
      if (elements.previewDiscount) elements.previewDiscount.textContent = "-" + payload.totals.discountAmount;
      if (elements.previewActual) elements.previewActual.textContent = payload.totals.actualAmount;

      if (elements.previewPromotions && payload.appliedPromotions && payload.appliedPromotions.length) {
        elements.previewPromotions.style.display = "";
        elements.previewPromotions.innerHTML =
          "<div class=\"fw-semibold mb-1\">命中促销</div>" +
          payload.appliedPromotions
            .map(function (promo) {
              return (
                "<div><span class=\"promo-tag\">" +
                escapeHtml(promo.strategyId) +
                "</span>" +
                escapeHtml(promo.strategyName) +
                " -¥" +
                escapeHtml(promo.discountAmount) +
                "</div>"
              );
            })
            .join("");
      } else if (elements.previewPromotions) {
        elements.previewPromotions.style.display = "none";
      }
    } catch (error) {
      if (requestId !== previewRequestId) {
        return;
      }
      if (elements.previewStatus) {
        elements.previewStatus.style.display = "";
        elements.previewStatus.textContent = "优惠预览暂不可用";
      }
      if (elements.previewDetail) elements.previewDetail.style.display = "none";
      if (elements.previewPromotions) elements.previewPromotions.style.display = "none";
    }
  }

  function renderCart() {
    const rows = Array.from(state.cart.values());
    if (!rows.length) {
      elements.cartBody.innerHTML =
        '<tr><td class="text-muted py-4" colspan="6">购物车为空。</td></tr>';
      updateSummary();
      return;
    }

    elements.cartBody.innerHTML = rows
      .map((item) => {
        const quantity = toDraftQuantity(item.quantity) || 1;
        const shelfStock = toWholeStock(item.shelfStock);
        const lineTotal = (quantity * Number(item.unitPrice)).toFixed(2);
        const decrementDisabled = quantity <= 1 ? "disabled" : "";
        const incrementDisabled = shelfStock > 0 && quantity >= shelfStock ? "disabled" : "";
        const productName = escapeHtml(item.productName);
        const productId = escapeHtml(item.productId);
        const batchId = escapeHtml(item.batchId);
        const escapedShelfStock = escapeHtml(item.shelfStock);
        return `
          <tr>
            <td>
              <div class="fw-semibold">${productName}</div>
              <div class="text-muted small">${productId}</div>
            </td>
            <td>${batchId}</td>
            <td>
              <div class="input-group input-group-sm quantity-stepper">
                <button class="btn btn-outline-secondary" type="button" data-batch="${batchId}" data-role="quantity-decrement" aria-label="减少 ${productName} 数量" ${decrementDisabled}>-</button>
                <input class="form-control text-center" type="number" min="1" max="${shelfStock}" step="1" value="${quantity}" data-batch="${batchId}" data-role="quantity">
                <button class="btn btn-outline-secondary" type="button" data-batch="${batchId}" data-role="quantity-increment" aria-label="增加 ${productName} 数量" ${incrementDisabled}>+</button>
              </div>
              <div class="text-muted small mt-1">可售 ${escapedShelfStock}</div>
            </td>
            <td>${Number(item.unitPrice).toFixed(2)}</td>
            <td>${lineTotal}</td>
            <td class="text-end">
              <button class="btn btn-sm btn-outline-danger" type="button" data-batch="${batchId}" data-role="remove">移除</button>
            </td>
          </tr>
        `;
      })
      .join("");

    updateSummary();
  }

  function renderCandidates(payload) {
    const batches = payload.batches || [payload];
    elements.candidateList.innerHTML = batches
      .map((item) => {
        const resolved = normalizeBatchRecord(item, payload);
        const productName = escapeHtml(resolved.productName);
        const productId = escapeHtml(resolved.productId);
        const batchId = escapeHtml(resolved.batchId);
        const unitPrice = escapeHtml(resolved.unitPrice);
        const shelfStock = escapeHtml(resolved.shelfStock);
        const expiryDate = escapeHtml(resolved.expiryDate);
        const shelfLocation = escapeHtml(resolved.shelfLocation || "未设置货架位置");
        return `
          <article class="candidate-card">
            <header>
              <div>
                <div class="fw-semibold">${productName}</div>
                <div class="text-muted small">${productId}</div>
              </div>
              <button class="btn btn-sm btn-primary" type="button"
                data-action="add-batch"
                data-batch-id="${batchId}"
                data-product-id="${productId}"
                data-product-name="${productName}"
                data-unit-price="${unitPrice}"
                data-shelf-stock="${shelfStock}">
                加入购物车
              </button>
            </header>
            <div class="candidate-meta">
              <span>批次 ${batchId}</span>
              <span>库存 ${shelfStock}</span>
              <span>到期 ${expiryDate}</span>
              <span>${shelfLocation}</span>
            </div>
          </article>
        `;
      })
      .join("");
  }

  function bindMember(member) {
    state.member = member;
    elements.memberChip.textContent = `${member.memberName} / ${member.memberPhone} / ${member.memberLevel}`;
    refreshPreview();
  }

  function addBatchToCart(batch) {
    const shelfStock = toWholeStock(batch.shelfStock);
    if (shelfStock <= 0) {
      const message = `批次 ${batch.batchId} 当前库存不足，未加入购物车。`;
      setStatus(message);
      setScanFeedback(message, "danger");
      return false;
    }

    const existing = state.cart.get(batch.batchId);
    const nextQuantity = existing ? toNumber(existing.quantity) + 1 : 1;
    if (nextQuantity > shelfStock) {
      const message = `批次 ${batch.batchId} 可售库存不足，当前购物车已达到 ${shelfStock}。`;
      setStatus(message);
      setScanFeedback(message, "danger");
      return false;
    }

    state.cart.set(batch.batchId, {
      batchId: batch.batchId,
      productId: batch.productId,
      productName: batch.productName,
      quantity: String(nextQuantity),
      unitPrice: batch.unitPrice,
      shelfStock: String(shelfStock),
    });
    setStatus(`已将批次 ${batch.batchId} 加入购物车。`);
    renderCart();
    saveDraftCart();
    refreshPreview();
    return true;
  }

  function addBatchFromDataset(dataset) {
    return addBatchToCart({
      batchId: dataset.batchId,
      productId: dataset.productId,
      productName: dataset.productName,
      unitPrice: dataset.unitPrice,
      shelfStock: dataset.shelfStock,
    });
  }

  async function adjustCartQuantity(batchId, delta) {
    const item = state.cart.get(batchId);
    if (!item) {
      return;
    }
    const payload = await fetchBatch(batchId);
    const refreshed = normalizeBatchRecord(payload);
    item.shelfStock = refreshed.shelfStock;
    item.unitPrice = refreshed.unitPrice;
    item.productId = refreshed.productId;
    item.productName = refreshed.productName;
    const currentQuantity = toDraftQuantity(item.quantity) || 1;
    const shelfStock = toWholeStock(item.shelfStock);
    const nextQuantity = currentQuantity + delta;
    if (nextQuantity < 1) {
      setStatus(`批次 ${batchId} 的数量不能低于 1。`);
      return;
    }
    if (shelfStock > 0 && nextQuantity > shelfStock) {
      const message = `批次 ${batchId} 可售库存不足，最多 ${shelfStock}。`;
      setStatus(message);
      setScanFeedback(message, "danger");
      return;
    }

    item.quantity = String(nextQuantity);
    state.cart.set(batchId, item);
    renderCart();
    saveDraftCart();
    refreshPreview();
  }

  async function lookupProduct() {
    const productId = elements.productId.value.trim();
    if (!productId) {
      setStatus("请先输入商品编号。");
      return;
    }
    const payload = await requestJson(`${config.lookupProductUrl}?product_id=${encodeURIComponent(productId)}`);
    renderCandidates(payload);
    if (payload.defaultBatchId) {
      const defaultBatch = payload.batches.find((item) => item.batchId === payload.defaultBatchId);
      if (defaultBatch) {
        addBatchToCart(normalizeBatchRecord(defaultBatch, payload));
      }
    }
    setStatus(`已加载商品 ${payload.productName} 的 ${payload.batches.length} 个可售批次。`);
  }

  async function fetchBatch(batchId) {
    const url = config.lookupBatchBaseUrl.replace("__BATCH__", encodeURIComponent(batchId));
    return requestJson(url);
  }

  async function processBatchScan(batchId) {
    if (state.scan.busy) {
      state.scan.queue.push(batchId);
      elements.batchId.value = "";
      setScanFeedback(`上一件处理中，已排队批次 ${batchId}。`, "working");
      return;
    }

    state.scan.busy = true;
    setStatus(`正在查询批次 ${batchId}。`);
    setScanFeedback(`正在查询批次 ${batchId}。`, "working");

    try {
      const payload = await fetchBatch(batchId);
      renderCandidates(payload);
      const added = addBatchToCart(normalizeBatchRecord(payload));
      if (added) {
        setScanFeedback(`已加入批次 ${payload.batchId}，可继续扫码。`, "success");
      }
    } catch (error) {
      const message = error.message || "扫码失败。";
      setStatus(message);
      setScanFeedback(message, "danger");
    } finally {
      state.scan.busy = false;
      elements.batchId.value = "";
      focusBatchInput();

      const queuedBatchId = state.scan.queue.shift();
      if (queuedBatchId) {
        window.setTimeout(() => processBatchScan(queuedBatchId), 0);
      }
    }
  }

  async function scanBatchInput() {
    const batchId = elements.batchId.value.trim();
    if (!batchId) {
      setStatus("请先输入批次号。");
      setScanFeedback("请先输入批次号。", "danger");
      focusBatchInput();
      return;
    }
    await processBatchScan(batchId);
  }

  async function searchMember() {
    const phone = elements.memberPhone.value.trim();
    if (!phone) {
      setStatus("请先输入会员手机号。");
      return;
    }
    const payload = await requestJson(`${config.searchMemberUrl}?phone=${encodeURIComponent(phone)}`);
    bindMember(payload);
    setStatus(`已绑定会员 ${payload.memberId}。`);
  }

  async function submitCheckout() {
    const items = Array.from(state.cart.values()).map((item) => ({
      batch_id: item.batchId,
      quantity: item.quantity,
    }));
    if (!items.length) {
      setStatus("请至少添加一项商品后再结账。");
      return;
    }
    for (const item of state.cart.values()) {
      const payload = await fetchBatch(item.batchId);
      const refreshed = normalizeBatchRecord(payload);
      item.shelfStock = refreshed.shelfStock;
      item.unitPrice = refreshed.unitPrice;
      item.productId = refreshed.productId;
      item.productName = refreshed.productName;
      state.cart.set(item.batchId, item);
      const shelfStock = toWholeStock(item.shelfStock);
      if (toDraftQuantity(item.quantity) > shelfStock) {
        renderCart();
        saveDraftCart();
        const message = `批次 ${item.batchId} 可售库存不足，最多 ${shelfStock}。`;
        setStatus(message);
        setScanFeedback(message, "danger");
        return;
      }
    }

    const payload = await requestJson(config.checkoutUrl, {
      method: "POST",
      body: JSON.stringify({
        member_id: state.member ? state.member.memberId : null,
        items,
      }),
    });

    state.cart.clear();
    state.member = null;
    clearDraftCart();
    elements.memberChip.textContent = "当前未绑定会员。";
    renderCart();
    refreshPreview();
    setStatus(`订单 ${payload.orderId} 已结账完成，实收金额 ${payload.totals.actualAmount}。`);
    window.location.href = `/pos/checkout-result/${encodeURIComponent(payload.orderId)}`;
  }

  document.addEventListener("click", async (event) => {
    const trigger = event.target.closest("[data-action], [data-role]");
    if (!trigger) {
      return;
    }

    try {
      if (trigger.dataset.action === "lookup-product") {
        await lookupProduct();
      } else if (trigger.dataset.action === "lookup-batch") {
        await scanBatchInput();
      } else if (trigger.dataset.action === "search-member") {
        await searchMember();
      } else if (trigger.dataset.action === "checkout") {
        await submitCheckout();
      } else if (trigger.dataset.action === "clear-cart") {
        state.cart.clear();
        clearDraftCart();
        renderCart();
        refreshPreview();
        setStatus("购物车已清空。");
      } else if (trigger.dataset.action === "add-batch") {
        addBatchFromDataset(trigger.dataset);
      } else if (trigger.dataset.role === "remove") {
        state.cart.delete(trigger.dataset.batch);
        renderCart();
        saveDraftCart();
        refreshPreview();
        setStatus(`已将批次 ${trigger.dataset.batch} 从购物车移除。`);
      } else if (trigger.dataset.role === "quantity-decrement") {
        await adjustCartQuantity(trigger.dataset.batch, -1);
      } else if (trigger.dataset.role === "quantity-increment") {
        await adjustCartQuantity(trigger.dataset.batch, 1);
      }
    } catch (error) {
      setStatus(error.message || "操作失败。");
    }
  });

  elements.batchId.addEventListener("keydown", (event) => {
    if (event.key !== "Enter") {
      return;
    }
    event.preventDefault();
    scanBatchInput();
  });

  document.addEventListener("change", async (event) => {
    const input = event.target.closest('[data-role="quantity"]');
    if (!input) {
      return;
    }
    const batchId = input.dataset.batch;
    const quantity = Number(input.value);
    const item = state.cart.get(batchId);
    if (!item) {
      return;
    }
    if (!Number.isFinite(quantity) || !Number.isInteger(quantity) || quantity <= 0) {
      input.value = item.quantity;
      setStatus(`批次 ${batchId} 的数量必须为正整数。`);
      return;
    }
    const payload = await fetchBatch(batchId);
    const refreshed = normalizeBatchRecord(payload);
    item.shelfStock = refreshed.shelfStock;
    item.unitPrice = refreshed.unitPrice;
    item.productId = refreshed.productId;
    item.productName = refreshed.productName;
    const shelfStock = toWholeStock(item.shelfStock);
    if (shelfStock > 0 && quantity > shelfStock) {
      input.value = item.quantity;
      const message = `批次 ${batchId} 可售库存不足，最多 ${shelfStock}。`;
      setStatus(message);
      setScanFeedback(message, "danger");
      return;
    }
    item.quantity = String(quantity);
    state.cart.set(batchId, item);
    renderCart();
    saveDraftCart();
    refreshPreview();
  });

  renderCart();
  restoreDraftCart().finally(function () {
    refreshPreview();
    focusBatchInput();
  });
})();
