# 开源引擎接入说明（AutoClip / MoneyPrinterTurbo / 麦田）

三件套已经克隆进 `engine/`（不入 Git，换机需重新克隆或从旧机拷 `engine/`）：

| 目录 | 仓库 | 用途 | 当前状态 |
|---|---|---|---|
| `engine/autoclip` | zhouxiaoka/autoclip（MIT） | 直播回放 / 长视频 → 高光竖屏切片 | 源码就绪，依赖未装；切片走内置 FFmpeg + 统一后处理 |
| `engine/mpt` | harry0703/MoneyPrinterTurbo（MIT） | 主题 → 脚本 → 配音 → 素材 → 成片 | 源码就绪，依赖未装；主题成片走内置品牌图卡成片 |
| `engine/maitian` | CzzzzzzJ/mdldm-maitian（MIT） | 只读采集自己账号的数据（不发布） | 源码就绪，未初始化 `config.json`；数据走 CSV 导入 |
| FFmpeg | imageio-ffmpeg 自带静态版（或放 `engine/ffmpeg/`） | 编码 / 叠加 / 规格转码 | **已就绪**（打包版内置） |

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

## 三、麦田（只读数据采集）

```powershell
cd engine\maitian
node src\init.mjs          # 安装向导：只配置需要采集数据的平台，不要配置自动发布平台
node src\hub.mjs metrics   # 只读采集（应用内「数据复盘 → 从麦田采集」会调用这条）
```

- 前提：本机 Node.js ≥ 22.5、Chrome，且按麦田说明在**专用 Chrome** 里登录自己的账号（只读后台，不发布、不互动、不存密码）。
- 采集结果看麦田自己的报告；如需进入本应用的数据看板，用「数据复盘 → 下载 CSV 模板」填好后导入。完全自动化需后续在 `core/engines.py` 的适配层里解析麦田库（v0.3 计划）。
- 当前兜底：`数据复盘 → 导入数据 CSV`（列：`content_id, day, platform, title, plays, likes, comments, saves, leads`）。

## 四、版本锁定

- 三件套都是浅克隆主分支，**建议定版后锁定 tag**：`git -C engine\autoclip checkout <tag>` 等；升级走「跑 3 条样片 → 质检通过 → 才切换」。
- `engine/` 不随更新包分发，也不会被更新器触碰；换机时整目录拷走即可。
- 本应用自身更新：`scripts/release.py` 产出 `创芯内容台-vX.Y.Z-win64.zip`（带 `update.json` + `files.sha256`）。把 zip 放进「设置 → 自动更新 → 收件箱／共享目录」，或发同事后让他在「设置 → 选择更新包」导入。
