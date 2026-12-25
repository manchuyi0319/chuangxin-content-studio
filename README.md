# 创芯内容台 · chuangxin-content-studio

Windows 桌面端「自媒体内容自动化流水线」应用：**系统自动完成 数据回流 → 选题 → 脚本/文案 → 剪辑/成片/图文卡 → 7 项质检 → 上架发布台，人只在应用里做最后一步「复制粘贴发布」**。

> 状态：**v0.3.0**（v0.2.0 完整桌面版 + 视觉模板轮换 + 可选 AI 配图 / 文案 API + 发布台预览加大）。
> 许可证：**MIT**。仓库：`https://github.com/manchuyi0319/chuangxin-content-studio`。

## 直接运行（本机）

- **打包版**：`dist\创芯内容台\创芯内容台.exe`（双击即用；未签名，首次运行 SmartScreen 点「更多信息 → 仍要运行」）
- **开发态**：`python main.py`（需 Python 3.11+、`pip install pywebview pystray imageio-ffmpeg pillow pyinstaller`）
- **浏览器预览界面**（仅调试）：`python scripts/dev_server.py` → 打开 `http://127.0.0.1:8899`

首次打开会生成 `workspace/`；在「今日发布」右上角点「立即跑一次」即可产出当天的 3 条内容（约 30 秒），随后逐项复制、下载、打开发布页粘贴发布，勾完 3 项点「已发布 ✓」。

> 排障：若个别受限桌面 / 管理员令牌下窗口空白，是 WebView2 渲染进程沙箱起不来；`main.py` 已内置 `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=--no-sandbox`（应用只加载自带页面与 127.0.0.1 本地媒体），正常无需手动设置。若仍异常看 `workspace\logs\app.log` 是否出现「界面已加载」。

## 已实现（v0.3.0）

| 页面 | 能做什么 |
|---|---|
| 今日发布 | 3 条成品卡片：竖屏视频/图文卡预览、抖音/视频号/小红书 tab 一键复制标题/正文/话题/首评、导出成片/图文卡/封面、打开发布页与发布包（Markdown）、核对清单、标记已发布 / 跳过 / 恢复、质检明细 |
| 内容日历 | 最近 14 天每天的产出与状态 |
| 选题池 | 每日自动评分选题、业务线均衡选 3 条、候选重掷、采用/丢弃、已产出回溯 |
| 素材库 | 扫描/添加素材文件夹、视频与图片索引（时长/分辨率/大小）、授权与脱敏开关；未授权/未脱敏的素材会被质检拦截 |
| 数据复盘 | 待发/已发/播放/点赞/评论/线索汇总、CSV 模板与导入、麦田只读采集入口、一键周报（Markdown 存 `exports/`） |
| 设置 | 开源引擎状态与目录、大模型（可选，不填走本地模板）、AI 视觉生成（可选，OpenAI 兼容 `/images/generations`）、每日调度与开机自启、关闭最小化托盘、自动更新（共享目录/收件箱/选择更新包）、口径与红线 |

**流水线**（`core/pipeline.py`）：数据回流 → 选题定稿 → 脚本与三平台文案 → 渲染（切片 `clip` / 主题成片 `theme` / 图文卡 `card`）→ 质检闸门（最多 2 次自动改稿重做）→ 装配发布包。日志与结果落 `runs` 表。

**质检 7 项硬闸门**（`core/qc.py`，无静默放行开关）：AI 标识 · 价格口径（只允许对外公开价，拦截成本价/渠道价/返佣等敏感词及任何未授权价格数字）· 禁用词/承诺（禁包就业月入过万等）· 事实查库（政策 35 条 / 作品 46 部 / 板块 7 个）· 素材授权与脱敏 · 近 30 天同质化 · 平台规格（标题字数、1080×1920、8–90s、图文卡 3 张）。

**渲染**（`core/render.py`）：
- `clip`：真实素材切片 + 统一叠加层（品牌胶囊、标题卡、AI 生成角标、声明），1080×1920 / 30fps / H.264 / faststart；封面自动抽真实画面帧
- `theme`：5 张品牌图卡（封面 + 3 要点 + 收尾）→ 20s 竖屏成片
- `card`：小红书 3 张图文卡（1080×1440）
- **视觉模板**：4 套配色（深海蓝 / 极光青 / 暮光紫 / 晨曦橙）× 4 种排版（左上 / 居中 / 底部大字 / 白卡面板），同一天 3 条按 slot 保证配色不重复、跨天换色；标题自动缩放避免孤字
- **可选 AI 配图**：设置里填 OpenAI 兼容图像接口后，每期封面先由模型生成底图，再叠加蒙版、标题、LOGO 与 AI 标识；关闭或失败自动回退模板

**开源引擎**（`core/engines.py`，已克隆进 `engine/`，不入库）：AutoClip、MoneyPrinterTurbo、麦田。设置页自动探测：就绪 → 标「开源」并调用；未装依赖 → 标「兜底」走内置实现。详见 `docs/ENGINES.md`。

## 目录结构

```
main.py              入口：单实例、pywebview 窗口、托盘、调度、退出/更新协调
core/                薄引擎（Python）：api / pipeline / render / qc / materials / topics / scripts / packer / metrics / updater / scheduler / media_server / engines / config / db / llm / visual
app/web/             界面静态资源（index.html / app.js / style.css / assets 含 LOGO 衍生图）
updater/updater_main.py  独立更新器（打包为 updater.exe，仅标准库）
scripts/             build.py（PyInstaller 打包）· release.py（生成更新 zip + 清单）· dev_server.py（浏览器预览）
tests/               test_updater.py（更新 5 项闭环测试）
docs/                ENGINES.md
engine/              开源三件套 + 可选 ffmpeg（不入库）
workspace/           用户数据（不入库）：config.json、data/ops.sqlite、outbox/、downloads/、exports/、logs/、backups/、updates/
version.json         版本号
```

## 打包与发布

```powershell
python scripts/build.py          # → dist\创芯内容台\创芯内容台.exe + updater.exe + _internal\
python scripts/release.py --notes "更新说明"
# → dist\releases\创芯内容台-v0.3.0-win64.zip（根含 update.json + files.sha256）
python tests/test_updater.py     # 更新闭环：正常包 / 坏包拒绝 / 低版本拒绝 / 缺清单拒绝 / 失败回滚
```

## 自动更新（程序自己覆盖旧版本）

更新包 = `scripts/release.py` 产出的 zip（根 `update.json` + `files.sha256`，逐文件 SHA-256）。

- **共享目录（多机全自动）**：把 zip 放进一个共享文件夹（微盘同步目录 / NAS / 局域网共享），同事在「设置 → 自动更新」填一次该目录；程序每 5 分钟扫描，发现更高版本自动取回并应用。
- **收件箱 / 手工投递（单机零配置）**：把 zip 放进 `workspace\updates\inbox\`，或「设置 → 选择更新包…」；校验通过后在空闲时应用并重启。
- **规则**：只替换 `_internal\`、`创芯内容台.exe`、`updater.exe`、`version.json`（以及包内存在的 `app\`/`core\`）；**绝不动 `workspace\` 与 `engine\`**；版本必须严格升高；`paused:true` 停发；哈希不符 / 缺清单 / 低版本一律拒绝并告警。
- **安全**：覆盖前把旧版备份到 `workspace\updates\rollback\`，失败自动还原并重启旧版；更新日志 `workspace\logs\updater.log`；`state.json` 记录已应用版本。
- **不打断生产**：渲染/质检运行时只暂存不应用，空闲后自动应用（设置可关自动应用）。

## 分发

发版后在 GitHub Releases 上传安装版与更新包 zip，可直接分发给使用者。换电脑 = 拷走整个 `workspace/` 目录。

## 开发约定

- `main` 保持可运行；改动走短分支 `feat/xxx`、`fix/xxx`；一次提交只做一件事。
- 发版：改 `version.json` 与 `core/__init__.py` → `scripts/build.py` → `scripts/release.py` → 传 Releases → 发 zip 或放共享目录。
- **严禁入库**：`workspace/`、`engine/`、素材视频、客户资料、内部报价 / 渠道 / 成本文档、`.env` 与密钥、`dist/`、`build/`。
- **红线（代码评审）**：不自动发布 / 不模拟登录 / 不自动填表；不绕过平台风控；质检闸门不许静默放行；AI 生成内容必带显式标识与声明；对外价格只引用口径库；更新器不得覆盖 `workspace/` 与 `engine/`。
- 许可证：MIT（见 LICENSE）。
