# 创芯内容台 · chuangxin-content-studio

Windows 桌面端「自媒体内容自动化流水线」应用：**系统自动完成 数据回流 → 选题 → 脚本/文案 → 剪辑/成片/图文卡（含配乐/旁白）→ 7 项质检 → 上架发布台，人只在应用里做最后一步「复制粘贴发布」**。

> 状态：**v0.4.1**（v0.4 麦田只读采集、AI 视频/配图多服务商、配乐与 TTS 旁白、抽屉与日志；v0.4.1 修复切片遮挡与话音不同步：顶部品牌条不遮挡原片、切点对齐停顿；发布助手随程序内置免装扩展；新增素材来源策略）。
> 许可证：**MIT**。仓库：`https://github.com/manchuyi0319/chuangxin-content-studio`。

## 直接运行（本机）

- **打包版**：`dist\创芯内容台\创芯内容台.exe`（双击即用；未签名，首次运行 SmartScreen 点「更多信息 → 仍要运行」）
- **开发态**：`python main.py`（需 Python 3.11+、`pip install pywebview pystray imageio-ffmpeg pillow pyinstaller`）
- **浏览器预览界面**（仅调试）：`python scripts/dev_server.py` → 打开 `http://127.0.0.1:8899`

首次打开会生成 `workspace/`；在「今日发布」右上角点「立即跑一次」即可产出当天的 3 条内容（约 30 秒），随后逐项复制、下载、打开发布页粘贴发布，勾完 3 项点「已发布 ✓」。

> 排障：若个别受限桌面 / 管理员令牌下窗口空白，是 WebView2 渲染进程沙箱起不来；`main.py` 已内置 `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=--no-sandbox`（应用只加载自带页面与 127.0.0.1 本地媒体），正常无需手动设置。若仍异常看 `workspace\logs\app.log` 是否出现「界面已加载」。

## 已实现（v0.4.1）

| 页面 | 能做什么 |
|---|---|
| 今日发布 | 3 条成品卡片：竖屏视频/图文卡预览（可播放，带声音）、抖音/视频号/小红书 tab 一键复制标题/正文/话题/首评、导出成片/图文卡/封面、打开发布页与发布包（Markdown）、核对清单、标记已发布 / 跳过 / 恢复、质检明细；**详情抽屉**（镜头时间线、质检明细、引用素材、产出文件、三平台文案快照）、**重试这条**、**导出今日全部**、**流水线日志**、发布超 24h 未回流提醒 |
| 内容日历 | 最近 14 天每天的产出与状态 |
| 选题池 | 每日自动评分选题、业务线均衡选 3 条、候选重掷、采用/丢弃、已产出回溯；**每条显示匹配素材与预计成片形态**（切片来源/时长、主题模板、图文卡） |
| 素材库 | 扫描/添加素材文件夹、视频与图片索引（时长/分辨率/大小）、授权与脱敏开关；未授权/未脱敏的素材会被质检拦截 |
| 数据复盘 | 待发/已发/播放/点赞/评论/线索汇总、**麦田采集与 CSV 导入分来源统计**、CSV 模板与导入、从麦田同步（不联网）、一键周报（Markdown 存 `exports/`） |
| 账号与数据源 | 麦田只读采集总控：环境体检（源码/Node/Chrome/配置/**内置发布助手**/库）、初始化麦田配置、打开登录页、体检登录态、立即采集（只读）、同步到看板、各平台账号状态（已登录/登录过期/已采集条数）、AI 能力灯（大模型/配图/视频/旁白）与当前素材策略、CSV 兜底与目录快捷入口 |
| 设置 | 开源引擎状态与目录、大模型（可选，不填走本地模板）、**素材来源策略**（自动 / 只用本地素材 / 优先 AI 生成）、**AI 配图多服务商**（OpenAI 兼容 / 火山方舟 Seedream / 自定义）、**AI 视频多协议**（方舟 Seedance / 可灵 Kling / 海螺 MiniMax / OpenAI 视频 / 自定义异步任务模板）、**旁白配音 TTS**（OpenAI 兼容 `/audio/speech`）、每日调度与定时采集、开机自启、关闭最小化托盘、自动更新、口径与红线 |

顶部工具栏可**折叠侧栏**；左下角状态按钮直达「账号与数据源」。

**流水线**（`core/pipeline.py`）：数据回流（麦田入库 + CSV） → 选题定稿 → 脚本与三平台文案 → 渲染（切片 `clip` / 主题成片 `theme` / 图文卡 `card`）→ 质检闸门（最多 2 次自动改稿重做）→ 装配发布包。日志与结果落 `runs` 表；流水线栏「日志」可看当前步骤、实时日志与最近 20 次运行耗时/结果，失败单条可在卡片上「重试这条」（只重做这一条，不重跑全天）。

**质检 7 项硬闸门**（`core/qc.py`，无静默放行开关）：AI 标识 · 价格口径（只允许对外公开价，拦截成本价/渠道价/返佣等敏感词及任何未授权价格数字）· 禁用词/承诺（禁包就业月入过万等）· 事实查库（政策 35 条 / 作品 46 部 / 板块 7 个）· 素材授权与脱敏 · 近 30 天同质化 · 平台规格（标题字数、1080×1920、8–90s、图文卡 3 张、**成片必须有音轨**）。

**渲染与声音**（`core/render.py` + `core/audio.py`）：
- `clip`：真实素材切片，**零遮挡**——叠加层只放在顶部 132px 品牌条（LOGO / 品牌名 / AI 标识），原片完整显示在品牌条下方、四周用原片虚化填充，原片自带的硬字幕、台标、水印原样保留；切点自动吸附到句间停顿（音频能量谷底 / 静音 / 镜头切换），避免半句话起止造成的「话音不同步」；1080×1920 / 30fps / H.264 / faststart；封面抽真实画面帧；**原片无音轨时自动补配乐**
- `theme`：品牌图卡幻灯片 → 20s 竖屏成片，**必带音轨**：内置合成的轻氛围配乐（4 套和声走向，按内容 seed 选；纯标准库生成，不联网）＋ 可选 TTS 旁白（旁白更长时自动拉长画面停留）→ ffmpeg 混音；可再接 **AI 视频开场**（AI 生成 9:16 片段裁切叠品牌层后接在幻灯片前，失败自动回退模板）
- `card`：小红书 3 张图文卡（1080×1440），无需音轨
- **视觉模板**：4 套配色（深海蓝 / 极光青 / 暮光紫 / 晨曦橙）× 4 种排版（左上 / 居中 / 底部大字 / 白卡面板），同一天 3 条按 slot 保证配色不重复、跨天换色；标题自动缩放避免孤字
- **可选 AI 配图 / AI 视频**：设置里按服务商填好接口即可启用；未配置或调用失败自动回退本地模板/配乐，不阻塞出片
- **AIGC 声明**：成片角标、文案声明、图文卡声明由质检强制校验

**数据源（`core/maitian.py`，A 为主 + CSV 兜底）**：
- 接入 `engine/maitian`（麦田，MIT）做**只读采集**：读取已登录账号后台的作品播放/互动数据，写入麦田本机库 `engine/maitian/data/hub.db`，再同步进本应用 `metrics` 表（标记 `source=maitian_account / maitian_episode`，按标题匹配到本应用内容，可重复同步不重复计）。
- 首次使用：`账号与数据源 → 初始化麦田配置 → 打开登录页`（自动打开专用 Chrome）→ 扫码登录 抖音 / 小红书 / B站 → 关闭该浏览器 → `体检登录态` → `立即采集（只读）`。**发布助手已随程序内置**（`engine/maitian/plugin`，取自开源仓库 CzzzzzzJ/mdldm-maitian-publisher，Apache-2.0，麦田以本地插件模式加载 `lib/publish.js`），**无需去 Chrome 应用商店搜索/安装扩展**；若删掉该目录，则回退为商店版模式（需在专用 Chrome 里手动安装一次扩展）。
- 之后每天到 `设置 → 调度 → 数据采集时间`（默认 07:00）自动采集并入库（可在设置关闭）；也可随时手动「立即采集 / 同步到看板」。
- **只读红线**：不发布、不模拟登录发布、不填表、不保存平台密码；采集范围只放抖音/小红书/B站的账号作品与已发布作品。
- 兜底：`数据复盘 → 导入数据 CSV`（列：`content_id, day, platform, title, plays, likes, comments, saves, leads`），任何时候都能用。
- 打包版/同事机：更新包不含 `engine\`，要启用麦田采集需把 `engine\maitian` 整个目录（含 `plugin\` 发布助手）放到程序目录的 `engine\maitian`（或设置 `engines.maitian` 指向已有目录），并安装 Node.js ≥ 22.5 与本机 Chrome；配置请在本机点「重写麦田配置」生成（不同机器路径/密钥不同）。

**开源引擎**（`core/engines.py`，已克隆进 `engine/`，不入库）：AutoClip、MoneyPrinterTurbo、麦田。设置页自动探测：就绪 → 标「开源」并调用；未装依赖 → 标「兜底」走内置实现。详见 `docs/ENGINES.md`。

## 目录结构

```
main.py              入口：单实例、pywebview 窗口、托盘、调度、退出/更新协调
core/                薄引擎（Python）：api / pipeline / render / audio / qc / materials / topics / scripts / packer / metrics / maitian / visual / updater / scheduler / media_server / engines / config / db / llm
app/web/             界面静态资源（index.html / app.js / style.css / assets 含 LOGO 衍生图）
updater/updater_main.py  独立更新器（打包为 updater.exe，仅标准库）
scripts/             build.py（PyInstaller 打包）· release.py（生成更新 zip + 清单）· dev_server.py（浏览器预览）
tests/               test_updater.py（更新 5 项闭环测试）
docs/                ENGINES.md
engine/              开源三件套 + 可选 ffmpeg（不入库）；maitian 的 config.json / data / chrome-profile 在 engine/maitian 与 workspace/maitian/
workspace/           用户数据（不入库）：config.json、data/ops.sqlite、outbox/、downloads/、exports/、logs/、backups/、updates/、maitian/（专用 Chrome 目录与采集工程）
version.json         版本号
```

## 打包与发布

```powershell
python scripts/build.py          # → dist\创芯内容台\创芯内容台.exe + updater.exe + _internal\
python scripts/release.py --notes "更新说明"
# → dist\releases\创芯内容台-v0.4.1-win64.zip（根含 update.json + files.sha256）
python tests/test_updater.py     # 更新闭环：正常包 / 坏包拒绝 / 低版本拒绝 / 缺清单拒绝 / 失败回滚
```

本机打包后需手动补两件（均不入更新包）：
- `workspace/`：沿用开发态数据（同事机首次运行会自动生成全新 workspace）
- `engine/maitian`（仅当要用麦田采集，含 `plugin\` 内置发布助手）：复制到 `dist\创芯内容台\engine\maitian`，并在界面里「重写麦田配置」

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
- **红线（代码评审）**：不自动发布 / 不模拟登录 / 不自动填表；不绕过平台风控；质检闸门不许静默放行；AI 生成内容必带显式标识与声明；对外价格只引用口径库；更新器不得覆盖 `workspace/` 与 `engine/`；麦田只读采集不得开启发布/互动/自动填表。
- 许可证：MIT（见 LICENSE）。
