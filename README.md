# 创芯内容台 · chuangxin-content-studio

Windows 桌面端「自媒体内容自动化流水线」应用：**系统自动完成 数据回流 → 选题 → 脚本/文案 → 剪辑/成片/图文卡（含配乐/旁白/字幕）→ 7 项质检 → 上架发布台，人只在应用里做最后一步「复制粘贴发布」**。

> 状态：**v0.5.0**（v0.5 开箱即用交付：麦田源码 + Node 运行时 + 发布助手随仓库/发布包交付，首次启动自动生成配置；AI 成本护栏、逐句旁白对齐 + SRT 字幕、素材语义匹配、数据闭环回写选题、整套复制与发布排期、日志轮转）。
> 许可证：**MIT**。仓库：`https://github.com/manchuyi0319/chuangxin-content-studio`。

## 直接运行（本机）

- **打包版 / 同事直接用（推荐，零配置）**：下载 Release 里的 `创芯内容台-v0.5.0-win64.zip`，解压到任意目录，双击 `创芯内容台.exe` 即用（首次运行 SmartScreen 点「更多信息 → 仍要运行」）。**无需安装 Python / Node / Chrome 扩展，也无需改任何配置**：麦田源码、Node 运行时、发布助手已随包内置，首次启动自动生成麦田配置并自动借用本机 Chrome 或 Edge；更新包同样解压即用。
- **开发态（开发者 / 重新打包）**：Python 3.11+，然后
  ```bash
  pip install -r requirements.txt
  python scripts/fetch_runtime.py   # 下载便携 Node v22.14.0 到 runtime/node/node.exe（83MB，不入 git）
  python main.py
  ```
- **浏览器预览界面**（仅调试）：`python scripts/dev_server.py` → 打开 `http://127.0.0.1:8899`

首次打开会生成 `workspace/`；在「今日发布」右上角点「立即跑一次」即可产出当天的 3 条内容（约 30 秒），随后逐项复制、下载、打开发布页粘贴发布，勾完 3 项点「已发布 ✓」。换电脑 = 拷走整个 `workspace/`（数据、配置、素材索引、密钥都在里面）。

> 排障：若个别受限桌面 / 管理员令牌下窗口空白，是 WebView2 渲染进程沙箱起不来；`main.py` 已内置 `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=--no-sandbox`（应用只加载自带页面与 127.0.0.1 本地媒体），正常无需手动设置。若仍异常看 `workspace\logs\app.log` 是否出现「界面已加载」。

## 已实现（v0.5.0）

| 页面 | 能做什么 |
|---|---|
| 今日发布 | 3 条成品卡片：竖屏视频/图文卡预览（带声音）、抖音/视频号/小红书 tab 一键复制标题/正文/话题/首评、**整套复制（一次粘贴全部文案）**、导出成片/图文卡/封面、打开发布页与发布包、核对清单、标记已发布 / 跳过 / 恢复、质检明细、计划发布时间；**发布排期抽屉**（按内容给出建议时间，可改时间自动保存并导出 `exports/发布排期_日期.md`）；**详情抽屉**（镜头时间线、质检明细、引用素材、产出文件含 SRT 字幕、三平台文案快照）、**重试这条**、**导出今日全部**、**流水线日志**、发布超 24h 未回流提醒、工具栏显示今日 AI 调用次数/上限 |
| 内容日历 | 最近 14 天每天的产出与状态 |
| 选题池 | 每日自动评分选题、业务线均衡选 3 条、**按近 30 天各业务线均播数据自动加权/降权**、候选重掷、采用/丢弃、已产出回溯；每条显示匹配素材与预计成片形态 |
| 素材库 | 扫描/添加素材文件夹（**多目录并发扫描**）、视频与图片索引、授权与脱敏开关；**出片时按标题/脚本语义匹配素材**（不再只按哈希轮换），未授权/未脱敏的素材会被质检拦截 |
| 数据复盘 | 待发/已发/播放/点赞/评论/线索汇总、麦田与 CSV 分来源统计、**近 30 天业务线表现表与数据建议**（自动回写到选题评分）、CSV 模板与导入、从麦田同步、一键周报（含业务线表，Markdown 存 `exports/`） |
| 账号与数据源 | 麦田只读采集总控：环境体检（源码 / **内置 Node 运行时** / **Chrome 或 Edge** / 配置 / 内置发布助手 / 库）、初始化或重写麦田配置（首次启动自动生成）、打开登录页、体检登录态、立即采集（只读）、同步到看板、各平台账号状态、AI 能力灯与素材策略、CSV 兜底 |
| 设置 | **AI 成本护栏**（启用开关、生成前确认、大模型/配图/视频/旁白每日上限、今日用量进度、调用台账、清空今日计数）、开源引擎状态与目录、大模型（可选）、素材来源策略、AI 配图多服务商、AI 视频多协议、旁白配音 TTS、每日调度与定时采集、开机自启、关闭最小化托盘、自动更新、口径与红线 |

顶部工具栏可**折叠侧栏**；左下角状态按钮直达「账号与数据源」。

**流水线**（`core/pipeline.py`）：数据回流（麦田入库 + CSV） → 选题定稿（近 30 天数据加权） → 脚本与三平台文案 → 渲染（切片 `clip` / 主题成片 `theme` / 图文卡 `card`）→ 质检闸门（最多 2 次自动改稿重做）→ 装配发布包。日志与结果落 `runs` 表，`workspace\logs\app.log` 超过 1.5MB 自动轮转保留 3 份。

**AI 成本护栏**（`core/aiguard.py`）：
- 每日上限（默认：大模型 60 次 / 配图 40 张 / 视频 6 条 / 旁白 60 句，可改，填 0 表示禁止）；每次真正发出的 AI 请求都写入 `ai_usage` 台账（provider / model / 成功失败）。
- 达到上限或未配置 Key 时自动跳过 AI、回退本地素材与模板，**流水线不断供**；开启「生成前确认」后，手动重跑会先弹窗让你决定本次是否调用 AI（取消 = 本次零费用本地出片）。

**字幕与旁白对齐**（`core/audio.py` + `core/render.py`）：
- 主题成片按镜头脚本逐句合成旁白（hook / 3 个要点 / CTA），每句时长驱动对应画面停留，混音时带固定起始延迟并补齐静音，避免话音不同步；同时生成标准 `subtitles.srt` 字幕文件（随成片放进 `outbox/<日期>/cXXXX/`，导出今日全部时一并复制为 `字幕.srt`）。
- 切片原片无音轨时自动补配乐；主题成片必带音轨（纯 Python 合成 4 套和声配乐，不联网）。

**质检 7 项硬闸门**（`core/qc.py`，无静默放行开关）：AI 标识 · 价格口径（只允许对外公开价，拦截成本价/渠道价/返佣等敏感词及任何未授权价格数字）· 禁用词/承诺（禁包就业月入过万等）· 事实查库（政策 35 条 / 作品 46 部 / 板块 7 个）· 素材授权与脱敏 · 近 30 天同质化 · 平台规格（标题字数、1080×1920、8–90s、图文卡 3 张、成片必须有音轨）。

**渲染与视觉**（`core/render.py` + `core/visual.py`）：
- `clip`：真实素材切片，**零遮挡**——叠加层只放顶部 132px 品牌条，原片完整显示在下方、四周虚化填充，原片自带字幕/台标原样保留；切点自动吸附到句间停顿（音频能量谷底 / 静音 / 镜头切换）；**素材按语义匹配**（标题 + 业务线 + 脚本二字组打分，未命中再哈希轮换）。
- `theme`：品牌图卡幻灯片 → 竖屏成片（逐页时长随旁白伸缩）→ 可选 AI 视频开场 / AI 配图底图，失败自动回退模板。
- `card`：小红书 3 张图文卡（1080×1440）。
- 视觉模板：4 套配色 × 4 种排版；同一天 3 条配色不重复。
- **AIGC 声明**：成片角标、文案声明、图文卡声明由质检强制校验。

**数据源（`core/maitian.py`，A 为主 + CSV 兜底）**：
- 接入 `engine/maitian`（麦田，MIT）做**只读采集**：读取已登录账号后台的作品播放/互动数据，写入 `engine/maitian/data/hub.db`，再同步进本应用 `metrics` 表（`source=maitian_account / maitian_episode`，按标题匹配内容，可重复同步不重复计）。
- **随程序交付**：`engine/maitian`（src / scripts / plugin 内置发布助手 / package.json 等源码，已纳入 Git 仓库）与 `runtime/node/node.exe`（Node v22.14.0，由 `scripts/fetch_runtime.py` 下载、随发布包分发，不进 Git）都已打入发布包；首次启动 `ensure_setup` 自动生成只读采集配置 `engine/maitian/config.json`，并自动检测本机 Chrome，找不到 Chrome 时用 Edge（CDP 协议一致）。
- 首次使用：`账号与数据源 → 打开登录页`（自动打开专用浏览器）→ 扫码登录 抖音 / 小红书 / B站 → 关闭该浏览器 → `体检登录态` → `立即采集（只读）`。**发布助手已内置**（`engine/maitian/plugin`，取自开源仓库 CzzzzzzJ/mdldm-maitian-publisher，Apache-2.0，麦田以本地插件模式加载 `lib/publish.js`），**无需去应用商店安装扩展**。
- 之后每天到 `设置 → 调度 → 数据采集时间`（默认 07:00）自动采集并入库；也可随时手动「立即采集 / 同步到看板」。
- **只读红线**：不发布、不模拟登录发布、不填表、不保存平台密码；采集范围只放抖音/小红书/B站的账号作品与已发布作品。
- 兜底：`数据复盘 → 导入数据 CSV`（列：`content_id, day, platform, title, plays, likes, comments, saves, leads`），任何时候都能用。
- 维护者说明：`engine/maitian/config.json`、`config.json.bak`、`data/`、`devices/` 属本机配置与数据，被 `.gitignore` 忽略，更新包也排除它们；程序更新时自动保留旧版这几个路径。若设置 `engines.maitian` 环境变量或配置指向其他目录也可复用。

**开源引擎**（`core/engines.py`）：AutoClip / MoneyPrinterTurbo 为可选项（源码放 `engine/`，不入库，未装依赖走内置兜底）；麦田已随程序内置。设置页自动探测状态，详见 `docs/ENGINES.md`。

## 目录结构

```
main.py              入口：单实例、pywebview 窗口、托盘、调度、退出/更新协调
core/                薄引擎（Python）：api / pipeline / render / audio / qc / materials / topics / scripts / packer / metrics / maitian / visual / updater / scheduler / media_server / engines / aiguard / config / db / llm / paths
app/web/             界面静态资源（index.html / app.js / style.css / assets 含 LOGO 衍生图）
updater/updater_main.py  独立更新器（打包为 updater.exe，仅标准库）
scripts/             build.py（PyInstaller 打包，自动拷贝麦田源码与 Node 运行时）· release.py（更新 zip + 清单）· fetch_runtime.py（下载便携 Node）· dev_server.py（浏览器预览）
tests/               test_updater.py（更新 5 项闭环测试）
docs/                ENGINES.md
engine/maitian/      麦田只读采集源码 + 内置发布助手（入库；config.json / data 不入库，首次启动自动生成）
runtime/             便携 Node 运行时（不入库，fetch_runtime.py 下载；打包时自动带上）
engine/autoclip、engine/mpt  可选开源引擎（不入库）
workspace/           用户数据（不入库）：config.json、data/ops.sqlite、outbox/、downloads/、exports/、logs/、backups/、updates/、maitian/
version.json         版本号
requirements.txt     开发态依赖
```

## 打包与发布

```powershell
python scripts/build.py          # → dist\创芯内容台\创芯内容台.exe + updater.exe + _internal\ + engine\ + runtime\
python scripts/release.py --notes "更新说明"
# → dist\releases\创芯内容台-v0.5.0-win64.zip（根含 update.json + files.sha256；含 engine+runtime，解压即用）
python tests/test_updater.py     # 更新闭环：正常包 / 坏包拒绝 / 低版本拒绝 / 缺清单拒绝 / 失败回滚
```

- `build.py` 会自动拷贝 `engine/maitian`（src / scripts / plugin + package.json 等，不含本机 config.json 与 data）与 `runtime/node/node.exe`（缺失时自动调用 `fetch_runtime.py` 下载）。
- 发布包**不再需要手工往 `dist` 里补 `engine/maitian` 或 Node**；`workspace/` 仍不入包，同事机首次运行自动生成全新 workspace（本机调试可在打包后拷一份开发态 workspace 到 `dist\创芯内容台\workspace`，并删掉 `.app.lock`、`logs\app.log`、`maitian\chrome-profile`）。

## 自动更新（程序自己覆盖旧版本）

更新包 = `scripts/release.py` 产出的 zip（根 `update.json` + `files.sha256`，逐文件 SHA-256；**已包含 `engine/` 与 `runtime/`**）。

- **共享目录（多机全自动）**：把 zip 放进一个共享文件夹（微盘同步目录 / NAS / 局域网共享），同事在「设置 → 自动更新」填一次该目录；程序每 5 分钟扫描，发现更高版本自动取回并应用。
- **收件箱 / 手工投递（单机零配置）**：把 zip 放进 `workspace\updates\inbox\`，或「设置 → 选择更新包…」；校验通过后在空闲时应用并重启。
- **规则**：只替换白名单 `app\`、`core\`、`engine\`、`runtime\`、`_internal\`、`创芯内容台.exe`、`updater.exe`、`version.json`；**绝不动 `workspace\`**；更新 `engine\` 后自动把旧版 `engine\maitian\config.json`、`config.json.bak`、`data\`、`devices\` 复制回新版目录（本机配置与采集数据不丢）；版本必须严格升高；哈希不符 / 缺清单 / 低版本一律拒绝并告警。
- **安全**：覆盖前把旧版备份到 `workspace\updates\rollback\`，失败自动还原并重启旧版；更新日志 `workspace\logs\updater.log`；`state.json` 记录已应用版本。
- **不打断生产**：渲染/质检运行时只暂存不应用，空闲后自动应用（设置可关自动应用）。

## 分发

发版后在 GitHub Releases 上传安装版与更新包 zip，可直接分发给使用者。**同事拿到 zip 解压双击 `创芯内容台.exe` 就能用**，不需要安装任何运行环境或配置。换电脑 = 拷走整个 `workspace/` 目录。

## 仓库同步与完整性

- 本仓库只放**产品源码与构建脚本**（含麦田采集源码与内置发布助手），`git push origin main` 后 GitHub 上就是最新完整源码；每次发版都会先 commit + push 再上传 Release。
- **有意不入库**：`workspace/`（各台机器的数据、密钥、素材索引）、`dist/` `build/`（编译产物）、`runtime/`（83MB 二进制，由 `scripts/fetch_runtime.py` 一键下载，发布包内已含）、`engine/autoclip` `engine/mpt`（可选开源引擎，体积大）、`engine/maitian/config.json` 与 `data/`（本机配置与采集数据）、素材视频与客户资料。
- 因此：**同事用 Release zip = 零配置开箱即用**；**开发者 clone 仓库**后只需 `pip install -r requirements.txt` + `python scripts/fetch_runtime.py` + `python main.py`（或直接 `python scripts/build.py` 重新打包）即可，无需手写配置。

## 开发约定

- `main` 保持可运行；改动走短分支 `feat/xxx`、`fix/xxx`；一次提交只做一件事。
- 发版：改 `version.json` 与 `core/__init__.py` → `scripts/build.py` → `scripts/release.py` → 传 Releases → 发 zip 或放共享目录。
- **严禁入库**：`workspace/`、`runtime/`、`dist/`、`build/`、素材视频、客户资料、内部报价 / 渠道 / 成本文档、`.env` 与密钥、`engine/maitian/config.json` 与 `data/`。
- **红线（代码评审）**：不自动发布 / 不模拟登录 / 不自动填表；不绕过平台风控；质检闸门不许静默放行；AI 生成内容必带显式标识与声明；对外价格只引用口径库；更新器不得覆盖 `workspace/`、更新 `engine/` 时必须保留本机配置与数据；麦田只读采集不得开启发布/互动/自动填表。
- 许可证：MIT（见 LICENSE）。
