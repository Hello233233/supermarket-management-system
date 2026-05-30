# 脚本使用说明

## 真实演示种子数据

在项目根目录运行：

```powershell
.\.venv\Scripts\python.exe scripts\seed_realistic_data.py --seed 20260528 --scale large --mode clear --as-of 2026-05-28 --yes
```

该命令会读取 `.env` 中的 SQL Server 连接配置，清空并重新生成核心业务演示数据，同时保留 `HelpDoc`。业务状态码的显示含义由 Python 枚举维护，SQL 仅使用 CHECK 约束限制取值范围。

生成后的登录账号：

```text
admin01 / password123
cashier01 / password123
warehouse01 / password123
finance01 / password123
```

常用变体：

```powershell
# 小规模快速试跑
.\.venv\Scripts\python.exe scripts\seed_realistic_data.py --seed 20260528 --scale small --mode clear --as-of 2026-05-28 --yes

# 中等规模演示数据
.\.venv\Scripts\python.exe scripts\seed_realistic_data.py --seed 20260528 --scale medium --mode clear --as-of 2026-05-28 --yes
```

重要参数：

- `--seed`：可重复的随机种子。
- `--scale`：数据规模，可选 `small`、`medium`、`large`。
- `--mode clear`：最终演示模式。会清空生成类业务表，并在一个事务中插入新数据。
- `--mode append`：实验性预检模式。只检查编号、账号、手机号等冲突，检查后会停止，不写入数据。
- `--as-of`：锚定日期，用于决定最近 12 个月订单窗口、批次、促销和日志时间。
- `--yes`：执行破坏性 `clear` 模式时必须提供。

脚本结束后查看打印出的 validation summary。只要校验失败，生成数据会回滚。

完整运维说明见 `docs/operations.md`。
