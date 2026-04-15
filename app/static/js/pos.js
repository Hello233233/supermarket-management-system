(function () {
  const configElement = document.getElementById("pos-config");
  if (!configElement) {
    return;
  }

  const config = JSON.parse(configElement.textContent);
  const state = {
    cart: new Map(),
    member: null,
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

  function updateSummary() {
    const rows = Array.from(state.cart.values());
    const totalQuantity = rows.reduce((sum, item) => sum + Number(item.quantity), 0);
    const totalAmount = rows.reduce(
      (sum, item) => sum + Number(item.quantity) * Number(item.unitPrice),
      0,
    );
    elements.cartLines.textContent = String(rows.length);
    elements.cartQuantity.textContent = totalQuantity.toFixed(3);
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
              <input class="form-control form-control-sm" type="number" min="0.001" step="0.001" value="${item.quantity}" data-batch="${item.batchId}" data-role="quantity">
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
        const resolved = {
          batchId: item.batchId,
          productId: payload.productId || item.productId,
          productName: payload.productName || item.productName,
          unitPrice: payload.retailPrice || item.retailPrice,
          shelfStock: item.shelfStock,
          expiryDate: item.expiryDate,
          shelfLocation: item.shelfLocation,
        };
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
                data-unit-price="${resolved.unitPrice}">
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

  function addBatchFromDataset(dataset) {
    const existing = state.cart.get(dataset.batchId);
    const nextQuantity = existing ? Number(existing.quantity) + 1 : 1;
    state.cart.set(dataset.batchId, {
      batchId: dataset.batchId,
      productId: dataset.productId,
      productName: dataset.productName,
      quantity: nextQuantity.toFixed(3),
      unitPrice: dataset.unitPrice,
    });
    setStatus(`已将批次 ${dataset.batchId} 加入购物车。`);
    renderCart();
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

  async function lookupBatch() {
    const batchId = elements.batchId.value.trim();
    if (!batchId) {
      setStatus("请先输入批次号。");
      return;
    }
    const url = config.lookupBatchBaseUrl.replace("__BATCH__", encodeURIComponent(batchId));
    const payload = await requestJson(url);
    renderCandidates(payload);
    setStatus(`已加载批次 ${payload.batchId}。`);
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
        await lookupBatch();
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
    item.quantity = quantity.toFixed(3);
    state.cart.set(batchId, item);
    renderCart();
  });

  renderCart();
})();
