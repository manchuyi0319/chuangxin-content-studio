# 开源引擎接入说明（AutoClip / MoneyPrinterTurbo / 麦田）

麦田（只读采集）已随仓库与发布包交付（`engine/maitian` 源码 + 内置发布助手）；AutoClip / MoneyPrinterTurbo 为可选引擎，需自行克隆到 `engine/`（不入 Git）：

| 目录 | 仓库 | 用途 | 当前状态 |
|---|---|---|---|
| `engine/autoclip` | zhouxiaoka/autoclip（MIT） | 直播回放 / 长视频 → 高光竖屏切片 | 源码就绪，依赖未装；切片走内置 FFmpeg + 统一后处理 |
| `engine/mpt` | harry0703/MoneyPrinterTurbo（MIT） | 主题 → 脚本 → 配音 → 素材 → 成片 | 源码就绪，依赖未装；主题成片走内置品牌图卡成片 |
| `engine/maitian` | CzzzzzzJ/mdldm-maitian（MIT） | 只读采集自己账号的数据（不发布） | **已内置**（v0.5）：源码 + 内置发布助手随程序/仓库交付，便携 Node v22.14.0 随发布包，首次启动自动生成配置，自动用 Chrome 或 Edge；`core/maitian.py` 只读适配 + 定时采集 |
| FFmpeg | imageio-ffmpeg 自带静态版（或放 `engine/ffmpeg/`） | 编码 / 叠加 / 规格转码 | **已就绪**（打包版内置） |
| Node 运行时 | Node.js v22.14.0 便携版（`runtime/node/node.exe`） | 运行麦田 `hub.mjs`（只读采集） | **已随包内置**（免安装；开发态 `python scripts/fetch_runtime.py` 下载） |

**应用会自动探测**：`设置 → 开源引擎接入` 里看到状态。
- 显示「开源」= 依赖已装、会自动调用对应开源 CLI；
- 显示「兜底」= 依赖未装，用内置实现出片，**功能与质检完全一致**；
- 显示「内置」= 本应用自带的 FFmpeg。

装上依赖后不需要改代码，重启应用即自动切到开源引擎（三类产物仍走同一套 7 项质检闸门）。

---

## 一、AutoClip（切片引擎）

```powershell
cd engine\autoclip
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
# 首次配置模型（按 README 填写 .env 里的 LLM / ASR Key）
copy env.example .env
```

- 应用调用：`.venv\Scripts\python.exe -m backend.cli produce <长视频> --json --out <目录>`（探测到 `.venv` 就绪后启用）。
- Whisper / 本地 ASR 与 LLM 高光筛选由其内部配置；没有 Key 时不建议启用。
- 超长直播回放（>1 小时）建议先用 FFmpeg 粗剪，再交给 AutoClip。
- 禁止事项：不要开启 AutoClip 的自动发布 / scheduling，只把它当切片引擎。

## 二、MoneyPrinterTurbo（主题成片引擎）

```powershell
cd engine\mpt
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy config.example.toml config.toml
# 在 config.toml 里填 LLM / TTS / Pexels 等配置（或只配本地素材）
```

- 应用调用：`.venv\Scripts\python.exe -m cli --subject "<选题>" --output <目录>`（探测到 `.venv` 就绪后启用）。
- 兜底模式（当前）用内置「品牌图卡成片」：每选题 5 张 1080×1920 幻灯片 → 20s 竖屏视频，带品牌胶囊、AI 标识、角标与收尾 CTA。
- 若启用 MPT，需自行确认其输出素材已获授权、且不含内部价格 / 渠道口径（我们的质检仍会拦文案，素材授权需在「素材库」确认）。
- 禁止事项：MPT 自带的一键发布必须关闭。

## 三、麦田（只读数据采集，v0.4 已接入）

> 2026-12-25 更新：应用已内置只读适配层 `core/maitian.py`，不再需要手工 CSV 才能进看板（CSV 仍保留为兜底）。

- 界面入口：左侧「账号与数据源」。**首次启动已自动完成配置**（`core/maitian.ensure_setup` 用 `config.example.json` 生成 `engine/maitian/config.json`：`driver: direct`、专用 `chromePort: 9333`、profile 放 `workspace/maitian/chrome-profile`、关闭 youtube/x/instagram/threads/zsz/kuaishou/zhihu/wechat、关闭 `accountTrafficAuto`、`auto: []` 不开自动发布；并把发布助手切到内置本地插件）。首次流程只剩三层：
  1. **打开登录页**：应用用内置 Node 执行 `src/hub.mjs login`，启动专用浏览器（本机 Chrome，找不到自动用 Edge）并打开登录页；扫码登录 抖音 / 小红书 / B站（发布助手已内置，无需装扩展），完成后关闭该浏览器。
  2. **体检登录态**：`node src/hub.mjs doctor`。
  3. **立即采集（只读）**：`node src/hub.mjs metrics-accounts` → `node src/hub.mjs metrics` → 应用读取 `engine/maitian/data/hub.db`（只读打开）写入本应用 `metrics` 表（`source=maitian_account` / `maitian_episode`，按标题自动匹配内容）。
- 定时：`设置 → 调度 → 数据采集时间`（默认每天 07:00）自动采集并入库；`workspace/maitian/` 存专用浏览器目录与采集工程目录。
- 依赖：**Node 运行时已随发布包内置**（`runtime/node/node.exe`，v22.14.0；无需用户安装 Node）；浏览器借用本机 Chrome 或 Edge 其一即可（Chrome 优先）；开发态 clone 仓库后执行 `python scripts/fetch_runtime.py` 下载 Node（可用环境变量 `CX_NODE_MIRROR` 换镜像）。
- 红线：只读账号后台作品数据，**不发布、不模拟登录发布、不填表、不保存平台密码**；采集配置里 `auto: []`，不要添加发布平台。
- 兜底：`数据复盘 → 导入数据 CSV`（列：`content_id, day, platform, title, plays, likes, comments, saves, leads`）任何时候可用。

## 四、声音与视觉生成（v0.4）

- **配乐**（`core/audio.py`）：纯 Python 标准库合成（不联网、不占 GPU），4 套和声走向、20s 约 6 秒生成；切片原片无音轨、主题成片都会自动补配乐，混入成片后由质检校验 `has_audio`（硬闸门）。
- **TTS 旁白**（可选）：设置里填 OpenAI 兼容 `/audio/speech`（Base / 模型 / 音色 / Key），主题成片自动把脚本写成旁白并与配乐混音；旁白更长时自动拉长画面停留；失败自动回退纯配乐。
- **AI 视频开场**（可选）：设置里选服务商（火山方舟 Seedance / 可灵 Kling / 海螺 MiniMax / OpenAI 视频 / 自定义异步任务模板），主题成片先出 9:16 片段裁切叠品牌层再接幻灯片；失败自动回退模板。
- **AI 配图底图**（可选）：OpenAI 兼容 `/images/generations` / 火山方舟 Seedream / 自定义路径解析；失败自动回退模板。
- 推荐首次接入顺序：先只用内置配乐（零配置能出片）→ 接 TTS 旁白 → 再接 AI 视频开场 / AI 配图。

## 五、版本锁定

- 麦田源码已纳入仓库（`engine/maitian/src` `scripts` `plugin` 等，112 个文件），其本机 `config.json`、`data/`、`devices/` 不入库；可选引擎 AutoClip / MoneyPrinterTurbo 若自行克隆，建议定版后锁定 tag，升级走「跑 3 条样片 → 质检通过 → 才切换」。
- 更新包已含 `engine/`（麦田源码 + 发布助手）与 `runtime/`（Node 运行时），**解压即用**；更新器覆盖 `engine/` 后自动保留旧版 `engine/maitian/config.json`、`config.json.bak`、`data/`、`devices/`，`workspace/` 永不触碰。AutoClip / MPT 不在包内，更新不影响它们。
- 本应用自身更新：`scripts/release.py` 产出 `创芯内容台-vX.Y.Z-win64.zip`（带 `update.json` + `files.sha256`）。把 zip 放进「设置 → 自动更新 → 收件箱／共享目录」，或发同事后让他在「设置 → 选择更新包」导入。
