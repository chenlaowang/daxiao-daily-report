# 李大霄每日报告（GitHub Actions 自动版）

每天北京时间 21:30（UTC 13:30）自动抓取 `jzzglod.site` 的公开接口，生成三份报告并发布到 GitHub Pages；配置微信推送后，每天把「简版操作」发到微信。

- 不需要登录 jzzglod.site：脚本只调用 `/api/*` 公开接口。
- 不需要开着你的电脑：任务跑在 GitHub 的免费 runner 上。
- 数据来源为第三方站点，部分为 T+1 或月度数据，仅供汇总参考，**不构成投资建议**。

## 三份报告

| 版本 | 页面 | 内容 |
|---|---|---|
| 📊 原始版 | `raw.html` | 网站原始数据可视化看板：温度 5 因子环形图、沪深300/上证、两融、ETF、指数 PE、好股票 Top12、破净稳健 Top10、行业资金条形图、**23 个行业板块温度/资金/信号卡片**、情绪走势、宏观卡片、救市五步 |
| 📖 详细版 | `detail.html` | 图文看板：顶部 4 个仪表卡 + 红绿灯颜色图例；红绿灯关键数据卡 12 张；5 张“看图说话”解读卡；**23 个行业温度热力图 + 23 张视觉卡片 + 逐行业完整解读（长文折叠到 details）**；规则化建议卡、盯盘信号卡。纯文字摘要与逐项解读可点击展开 |
| ⚡ 简版 | `simple.html` | 一句话结论、今天可以做什么 3 条、别做什么 3 条、**23 个行业板块操作分类表（低估分批 / 合理持有 / 高位不追）**、盯信号 5 条，适合每天只看这一页 |
| 首页 | `index.html` | 三份报告入口 + 往期归档 |

### 颜色规则（三版统一）

- **温度 / 估值区间**：绿 = 低 / 偏冷 / 便宜（温度 <40、估值分位 <40%）；黄 = 中性（40–60）；橙 = 偏高（60–80）；红 = 高 / 偏热 / 贵（≥80）。
- **涨跌 / 资金流**：A 股习惯红涨绿跌——红 = 正向（上涨 / 净流入 / 增持 / 入场）；绿 = 负向（下跌 / 净流出 / 减持 / 偏冷或恐惧）。
- 详细版核心看板、解读卡、行业热力图与 23 张行业卡均按上述规则着色；原始版的温度环、情绪环、行业卡同步着色；长段解读折叠在“展开完整解读 / 展开完整文字解读”中，先看图再看字。

页面地址（仓库名为 `daxiao-daily-report` 时）：

- 首页：`https://chenlaowang.github.io/daxiao-daily-report/`
- 原始版：`https://chenlaowang.github.io/daxiao-daily-report/raw.html`
- 详细版：`https://chenlaowang.github.io/daxiao-daily-report/detail.html`
- 简版：`https://chenlaowang.github.io/daxiao-daily-report/simple.html`
- 往期归档：`site/archive/{raw,detail,simple}-YYYY-MM-DD.html`
- 每日数据快照：`site/data/YYYY-MM-DD.json`（用于次日计算变化）

## 微信推送配置（Server酱 / PushPlus 二选一）

GitHub 仓库：`https://github.com/chenlaowang/daxiao-daily-report`

### 方案 A：Server酱（推荐，微信扫码即用）

1. 打开 https://sct.ftqq.com/ ，用微信扫码登录。
2. 复制页面上的 `SendKey`。
3. 打开 GitHub 仓库 → **Settings → Secrets and variables → Actions → New repository secret**。
4. Name 填 `SERVERCHAN_SENDKEY`，Value 粘贴 SendKey，保存。
5. 到 **Actions → Daily Daxiao Report → Run workflow** 手动跑一次，微信应收到「李大霄每日报告」推送。

### 方案 B：PushPlus

1. 打开 https://www.pushplus.plus/ ，用微信扫码登录，复制 `token`。
2. 在 GitHub 仓库同样位置新建 secret，Name 填 `PUSHPLUS_TOKEN`，Value 粘贴 token。
3. 手动 Run workflow 验证。

说明：脚本优先用 `SERVERCHAN_SENDKEY`，没有则用 `PUSHPLUS_TOKEN`；两个都没配时 Action 仍会成功，只是跳过推送（日志里有 WARN）。推送内容是 `site/latest.json` 里的 Markdown（当天简版结论、行业板块低估/高位摘要、3 条操作、3 条别做、3 条盯盘信号 + 报告链接）。

## 自动运行

`.github/workflows/daily.yml`：

- `cron: "30 13 * * *"`：每天 UTC 13:30 = 北京时间 21:30（GitHub 定时任务可能有几分钟延迟）。
- 支持在 Actions 页面点击 **Run workflow** 手动触发。
- 每次运行会提交 `site/` 到仓库保留归档，并部署到 GitHub Pages。
- 需要仓库为公开（GitHub 免费版 Pages 要求公开仓库）。

## 本地运行

```bash
python generate_report.py          # 生成 site/ 下的三份报告、归档和 latest.json
set SERVERCHAN_SENDKEY=xxx         # 可选：测试微信推送（PowerShell 用 $env:SERVERCHAN_SENDKEY="xxx"）
python push_wechat.py
```

生成文件：

- `site/index.html`、`raw.html`、`detail.html`、`simple.html`
- `site/archive/{raw,detail,simple}-YYYY-MM-DD.html`
- `site/data/YYYY-MM-DD.json`
- `site/latest.json`

## 修改

- 改时间：编辑 `.github/workflows/daily.yml` 里的 cron（注意 cron 用 UTC）。
- 改内容：编辑 `generate_report.py` 的 `render_raw / render_detail / render_simple` 或数据提取逻辑。
- 接口字段若变化，脚本会打印 `fetch failed ...` 并让 Action 失败，可在 Actions 日志中看到；可选接口失败会打印 `WARN` 但仍出报告。
