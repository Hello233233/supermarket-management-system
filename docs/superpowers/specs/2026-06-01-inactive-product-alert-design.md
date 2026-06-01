# 停用商品库存预警语义修正

## 背景

库存预警页面当前把两种不同情况合并为同一个 `unsellable` 分类：

- 货架库存为 0，确实没有可售库存。
- 商品被停用，但货架上仍有库存。

这导致停用商品在货架库存充足时仍显示“不可售 / 高”，并给出“货架无可售库存，请补货或调整商品状态。”的处理建议。该建议与页面上的货架库存数值矛盾，也把无效动作“补货”推荐给了停用商品场景。

## 目标

- 将“商品停用”和“货架无可售库存”拆成不同预警原因。
- 停用商品但货架有库存时，严重程度显示为中，而不是高。
- 停用商品建议明确提示商品被停用，建议重新启用商品或下架处理货架库存。
- 停用商品建议不得提示补货，也不得声称货架无可售库存。
- 保持真正货架无库存的 `unsellable` 预警为高严重程度，并继续提示补货或调整状态。
- 页面 JSON、HTML 展示和 `/alerts/export` Excel 导出使用同一套分类与建议文本。

## 非目标

- 不调整库存预警页面布局。
- 不改动商品启用、停用或上下架业务流程。
- 不改变低库存、临期、过期、暂存不可售预警的既有含义。
- 不引入新的筛选项或新的页面操作入口。

## 方案

采用独立分类 `inactive_product` 表示“商品被停用”。`unsellable` 仅表示货架库存为 0 或更低。

`AlertService._summarize_product_alert()` 的分类规则调整为：

- `shelf_stock_total <= 0` 时追加 `unsellable`。
- `not product.is_active` 时追加 `inactive_product`。
- 低库存、临期、过期、暂存不可售规则保持不变。

分类展示新增：

- `inactive_product`: `商品停用`

建议文案新增：

- `inactive_product`: `商品被停用，请重新启用商品或下架处理货架库存。`

推荐顺序中，`inactive_product` 放在 `low_stock` 之后、`held_unavailable` 和 `unsellable` 之前。这样组合预警中先展示到期风险和低库存，再展示商品状态问题。

## 严重程度

严重程度规则改为按分类集合判断：

- 高：包含 `held_unavailable`、`expired` 或 `unsellable`。
- 中：包含 `inactive_product`、`low_stock` 或 `near_expiry`，且没有高严重程度分类。

因此停用商品但货架库存大于 0 时为中预警；停用商品同时货架无库存时仍为高预警，因为真实存在无货架可售库存问题。

`sellableState` 继续由严重程度决定：高为 `not_sellable`，中为 `alert`。这保持现有页面汇总口径稳定，同时让“停用但有货”进入预警而不是不可售高危统计。

## 数据流

`AlertService.list_alerts()` 继续构建商品级聚合预警。页面、JSON 和导出均消费同一个 alert payload：

- `category` 和 `categoryLabel` 包含新分类。
- `categories` 包含 `inactive_product`。
- `recommendations` 包含 `type=inactive_product` 的独立建议。
- `recommendation` 是建议文本拼接，供 Excel 导出继续使用。

模板无需新增专用分支。现有 `recommendations` 循环会渲染新的建议徽章，导出逻辑会自然写入拼接后的 `recommendation`。

## 错误处理

如果商品同时触发多个预警，继续按现有组合建议机制展示多条建议，不丢失任何原因。

如果商品状态字段出现未知值，沿用 `Product.is_active` 的现有判断结果；本次不扩大模型状态校验范围。

## 测试

采用测试先行：

1. 新增回归测试：停用商品、货架库存大于 0、无到期风险时，`/alerts` JSON 返回 `inactive_product`，严重程度为 `medium`，建议包含“商品被停用”，且不包含“补货”或“货架无可售库存”。
2. 同一测试检查 HTML 页面渲染 `data-alert-recommendation="inactive_product"`，页面文本不出现误导性补货建议。
3. 补充导出断言：`/alerts/export` 的处理建议列写入停用商品建议，并且不包含补货建议。
4. 运行聚焦回归：`tests/unit/test_alert_service.py` 与相关 `/alerts` 契约测试。

## 验收标准

- 停用但货架库存充足的商品不再显示 `不可售 / 高`。
- 停用但货架库存充足的商品显示中预警。
- 处理建议明确说明商品被停用，并建议启用商品或下架处理货架库存。
- 不再对停用但有货架库存的商品提示补货。
- 货架库存为 0 的商品仍显示高预警和无可售库存建议。
