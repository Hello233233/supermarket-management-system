(function () {
  const configElement = document.getElementById("pos-config");
  if (!configElement) {
    return;
  }

  const config = JSON.parse(configElement.textContent);
  const state = {
    cart: new Map(),
    member: null,
    scan: {
      busy: false,
      queue: [],
    },
  };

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
        const lineTotal = (Number(item.quantity) * Number(item.unitPrice)).toFixed(2);
        return `
          <tr>
            <td>
              <div class="fw-semibold">${item.productName}</div>
              <div class="text-muted small">${item.productId}</div>
            </td>
            <td>${item.batchId}</td>
            <td>
              <input class="form-control form-control-sm" type="number" min="1" max="${item.shelfStock}" step="1" value="${item.quantity}" data-batch="${item.batchId}" data-role="quantity">
              <div class="text-muted small mt-1">可售 ${item.shelfStock}</div>
            </td>
            <td>${Number(item.unitPrice).toFixed(2)}</td>
            <td>${lineTotal}</td>
            <td class="text-end">
              <button class="btn btn-sm btn-outline-danger" type="button" data-batch="${item.batchId}" data-role="remove">移除</button>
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
        return `
          <article class="candidate-card">
            <header>
              <div>
                <div class="fw-semibold">${resolved.productName}</div>
                <div class="text-muted small">${resolved.productId}</div>
              </div>
              <button class="btn btn-sm btn-primary" type="button"
                data-action="add-batch"
                data-batch-id="${resolved.batchId}"
                data-product-id="${resolved.productId}"
                data-product-name="${resolved.productName}"
                data-unit-price="${resolved.unitPrice}"
                data-shelf-stock="${resolved.shelfStock}">
                加入购物车
              </button>
            </header>
            <div class="candidate-meta">
              <span>批次 ${resolved.batchId}</span>
              <span>库存 ${resolved.shelfStock}</span>
              <span>到期 ${resolved.expiryDate}</span>
              <span>${resolved.shelfLocation || "未设置货架位置"}</span>
            </div>
          </article>
        `;
      })
      .join("");
  }

  function bindMember(member) {
    state.member = member;
    elements.memberChip.textContent = `${member.memberName} / ${member.memberPhone} / ${member.memberLevel}`;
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

  async function lookupProduct() {
    const productId = elements.productId.value.trim();
    if (!productId) {
      setStatus("请先输入商品编号。");
      return;
    }
    const payload = await requestJson(`${config.lookupProductUrl}?product_id=${encodeURIComponent(productId)}`);
    renderCandidates(payload);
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

    const payload = await requestJson(config.checkoutUrl, {
      method: "POST",
      body: JSON.stringify({
        member_id: state.member ? state.member.memberId : null,
        items,
      }),
    });

    state.cart.clear();
    state.member = null;
    elements.memberChip.textContent = "当前未绑定会员。";
    renderCart();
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
      } else if (trigger.dataset.action === "add-batch") {
        addBatchFromDataset(trigger.dataset);
      } else if (trigger.dataset.role === "remove") {
        state.cart.delete(trigger.dataset.batch);
        renderCart();
        setStatus(`已将批次 ${trigger.dataset.batch} 从购物车移除。`);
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

  document.addEventListener("change", (event) => {
    const input = event.target.closest('[data-role="quantity"]');
    if (!input) {
      return;
    }
    const batchId = input.dataset.batch;
    const quantity = Number(input.value);
    if (!Number.isFinite(quantity) || quantity <= 0) {
      state.cart.delete(batchId);
      renderCart();
      setStatus(`批次 ${batchId} 的数量无效，已从购物车移除。`);
      return;
    }
    const item = state.cart.get(batchId);
    if (!item) {
      return;
    }
    const shelfStock = toNumber(item.shelfStock);
    if (shelfStock > 0 && quantity > shelfStock) {
      input.value = item.quantity;
      const message = `批次 ${batchId} 可售库存不足，最多 ${shelfStock}。`;
      setStatus(message);
      setScanFeedback(message, "danger");
      return;
    }
    if (!Number.isInteger(quantity)) {
      input.value = item.quantity;
      setStatus(`批次 ${batchId} 的数量必须为整数。`);
      return;
    }
    item.quantity = String(quantity);
    state.cart.set(batchId, item);
    renderCart();
  });

  renderCart();
  focusBatchInput();
})();
