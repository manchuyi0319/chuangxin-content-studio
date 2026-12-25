# 创芯内容台 · chuangxin-content-studio

Windows 桌面端「自媒体内容自动化流水线」应用：**系统自动完成 数据回流 → 选题 → 脚本/文案 → 剪辑/成片/图文卡（含配乐/旁白/字幕）→ 7 项质检 → 上架发布台，人只在应用里做最后一步「复制粘贴发布」**。

> 状态：**v0.6.0**（脱敏安装版 + 桌面快捷方式 + GitHub Releases 在线自动更新 + 公开仓库 MIT 协议）。
> 许可证：**MIT**（见 [LICENSE](LICENSE)）。仓库：`https://github.com/manchuyi0319/chuangxin-content-studio`（Public）。

## 给使用者：安装与使用（零配置）

1. 下载 Release 里的 **`创芯内容台-v0.6.0-win64-安装版.zip`**，解压到任意文件夹。
2. 双击 **`安装.bat`**：自动复制到 `%LOCALAPPDATA%\Programs\创芯内容台`，在**桌面**和**开始菜单**创建「创芯内容台」快捷方式并启动（免管理员权限）。
3. 之后双击桌面图标即可使用；首次打开等几秒会自动生成当天 3 条内容（也可点「立即跑一次」）。

**不需要安装 Python / Node / 浏览器扩展，也不需要填写任何配置**：麦田只读采集源码、Node 运行时（v22.14.0）、内置发布助手已随包内置；首次启动自动生成麦田配置，并自动借用本机 Chrome（找不到则用 Edge）；首次启动还会自动补齐桌面快捷方式（删了可在「设置 → 每日调度与桌面 → 创建/修复桌面快捷方式」重建）。

- 也可直接下载 `创芯内容台-v0.6.0-win64.zip` 解压双击 `创芯内容台.exe`（便携版，首次启动同样自动建快捷方式）。
- 首次运行若遇 SmartScreen 提示，点「更多信息 → 仍要运行」。
- 数据全部在本机 `workspace/`（配置、内容、素材索引、密钥）；换电脑拷走整个应用目录即可。

## 自动更新（程序自己覆盖旧版本）

更新包 = `scripts/release.py` 产出的 zip（根 `update.json` + `files.sha256`，逐文件 SHA-256；**已包含 `engine/` 与 `runtime/`**）。

- **GitHub Releases 在线更新（默认开启）**：程序定时查询公开仓库的最新 Release，发现新版本自动在后台下载（`workspace/updates/inbox/github-vX.Y.Z.zip`）、逐文件校验，空闲时交给 `updater.exe` **覆盖旧版并重启**。也可在「设置 → 自动更新 → 立即检查更新 / 下载并应用」手动触发。
- **共享目录（可选，多机全自动）**：把 zip 放进共享文件夹（微盘同步目录 / NAS / 局域网共享），填一次目录即可。
- **收件箱 / 手工投递**：把 zip 放进 `workspace\updates\inbox\`，或「设置 → 选择更新包…」。
- **规则**：只替换白名单 `app\`、`core\`、`engine\`、`runtime\`、`_internal\`、`创芯内容台.exe`、`updater.exe`、`version.json`；**绝不动 `workspace\`**；更新 `engine\` 后自动把旧版 `engine\maitian\config.json`、`config.json.bak`、`data\`、`devices\` 复制回新版目录（本机配置与采集数据不丢）；版本必须严格升高；哈希不符 / 缺清单 / 低版本一律拒绝并告警。
- **安全**：覆盖前把旧版备份到 `workspace\updates\rollback\`，失败自动还原并重启旧版；更新日志 `workspace\logs\updater.log`；`state.json` 记录已应用版本。
- **不打断生产**：渲染/质检运行时只暂存不应用，空闲后自动应用（设置可关自动应用）。

## 已实现（v0.6.0）

| 页面 | 能做什么 |
|---|---|
| 今日发布 | 3 条成品卡片：竖屏视频/图文卡预览（带声音）、抖音/视频号/小红书 tab 一键复制标题/正文/话题/首评、**整套复制（一次粘贴全部文案）**、导出成片/图文卡/封面、打开发布页与发布包、核对清单、标记已发布 / 跳过 / 恢复、质检明细、计划发布时间；**发布排期抽屉**（按内容给出建议时间，可改时间自动保存并导出 `exports/发布排期_日期.md`）；**详情抽屉**（镜头时间线、质检明细、引用素材、产出文件含 SRT 字幕、三平台文案快照）、**重试这条**、**导出今日全部**、**流水线日志**、发布超 24h 未回流提醒、工具栏显示今日 AI 调用次数/上限 |
| 内容日历 | 最近 14 天每天的产出与状态 |
| 选题池 | 每日自动评分选题、业务线均衡选 3 条、**按近 30 天各业务线均播数据自动加权/降权**、候选重掷、采用/丢弃、已产出回溯；每条显示匹配素材与预计成片形态 |
| 素材库 | 扫描/添加素材文件夹（**多目录并发扫描**）、视频与图片索引、授权与脱敏开关；**出片时按标题/脚本语义匹配素材**，未授权/未脱敏的素材会被质检拦截 |
| 数据复盘 | 待发/已发/播放/点赞/评论/线索汇总、麦田与 CSV 分来源统计、**近 30 天业务线表现表与数据建议**（自动回写到选题评分）、CSV 模板与导入、从麦田同步、一键周报（含业务线表，Markdown 存 `exports/`） |
| 账号与数据源 | 麦田只读采集总控：环境体检（源码 / **内置 Node 运行时** / **Chrome 或 Edge** / 配置 / 内置发布助手 / 库）、初始化或重写麦田配置（首次启动自动生成）、打开登录页、体检登录态、立即采集（只读）、同步到看板、各平台账号状态、AI 能力灯与素材策略、CSV 兜底 |
| 设置 | **AI 成本护栏**（启用开关、生成前确认、大模型/配图/视频/旁白每日上限、今日用量进度、调用台账、清空今日计数）、开源引擎状态与目录、大模型（可选）、素材来源策略、AI 配图多服务商、AI 视频多协议、旁白配音 TTS、每日调度与定时采集、开机自启、关闭最小化托盘、**创建/修复桌面快捷方式**、自动更新（GitHub 在线 + 共享目录/收件箱）、口径与红线 |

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

## 开发与打包

```bash
# Python 3.11+
pip install -r requirements.txt
python scripts/fetch_runtime.py   # 下载便携 Node v22.14.0 到 runtime/node/node.exe（83MB，不入 git）
python main.py                     # 源码运行；或 python scripts/dev_server.py 浏览器预览 http://127.0.0.1:8899
```

```powershell
python scripts/build.py          # → dist\创芯内容台\创芯内容台.exe + updater.exe + _internal\ + engine\ + runtime\
python scripts/release.py --notes "更新说明"
# → dist\releases\创芯内容台-vX.Y.Z-win64.zip（根含 update.json + files.sha256；含 engine+runtime，解压即用）
python scripts/make_installer.py
# → dist\releases\创芯内容台-vX.Y.Z-win64-安装版.zip（顶层「创芯内容台/」，含 安装.bat + 使用说明.txt；不含 workspace / 本机配置）
python tests/test_updater.py     # 更新闭环：正常包 / 坏包拒绝 / 低版本拒绝 / 缺清单拒绝 / 失败回滚
```

- `build.py` 会自动拷贝 `engine/maitian`（src / scripts / plugin + package.json 等，不含本机 config.json 与 data）与 `runtime/node/node.exe`（缺失时自动调用 `fetch_runtime.py` 下载）。
- **发布**：`git commit && git push` → 在 GitHub Releases 上传 `chuangxin-content-studio-vX.Y.Z-win64.zip`（既给手动下载，也是程序在线更新源）→ 需要发微信时用安装版 zip。
- 在线更新默认仓库在 `workspace/config.json` 的 `update.github_repo`（默认本仓库），`update.github_check` 可关；检查间隔 `update.poll_minutes`。

## 目录结构

```
main.py              入口：单实例、pywebview 窗口、托盘、调度、退出/更新协调、首次启动建快捷方式
core/                薄引擎（Python）：api / pipeline / render / audio / qc / materials / topics / scripts / packer / metrics / maitian / visual / updater / scheduler / media_server / engines / aiguard / shortcut / config / db / llm / paths
app/web/             界面静态资源（index.html / app.js / style.css / assets 含 LOGO 衍生图）
updater/updater_main.py  独立更新器（打包为 updater.exe，仅标准库）
scripts/             build.py · release.py · make_installer.py · fetch_runtime.py · dev_server.py · installer/（安装脚本与说明）
tests/               test_updater.py（更新 5 项闭环测试）
docs/                ENGINES.md
engine/maitian/      麦田只读采集源码 + 内置发布助手（入库；config.json / data 不入库，首次启动自动生成）
runtime/             便携 Node 运行时（不入库，fetch_runtime.py 下载；打包时自动带上）
engine/autoclip、engine/mpt  可选开源引擎（不入库）
workspace/           用户数据（不入库）：config.json、data/ops.sqlite、outbox/、downloads/、exports/、logs/、backups/、updates/、maitian/
version.json         版本号
requirements.txt     依赖
```

## 开发约定与红线

- `main` 保持可运行；一次提交只做一件事。
- 发版：改 `version.json` 与 `core/__init__.py` → `scripts/build.py` → `scripts/release.py` → `scripts/make_installer.py` → 传 Releases → 发安装版 zip。
- **严禁入库**：`workspace/`、`runtime/`、`dist/`、`build/`、素材视频、客户资料、内部报价 / 渠道 / 成本文档、`.env` 与密钥、`engine/maitian/config.json` 与 `data/`。
- **红线**：不自动发布 / 不模拟登录 / 不自动填表；不绕过平台风控；质检闸门不许静默放行；AI 生成内容必带显式标识与声明；对外价格只引用口径库，代码不固化任何内部报价；更新器不得覆盖 `workspace/`、更新 `engine/` 时必须保留本机配置与数据；麦田只读采集不得开启发布/互动/自动填表。
- 许可证：MIT（见 LICENSE）。第三方组件许可见各目录 LICENSE（麦田 MIT、内置发布助手 Apache-2.0、Node.js MIT）。
