# 创芯内容台 · chuangxin-content-studio

Windows 桌面端「自媒体内容自动化流水线」应用：**系统自动完成选题 → 脚本 → 剪辑 → 质检 → 数据回流，人只在应用里做最后一步「复制粘贴发布」**。

> 状态：方案已定稿，产品开发按里程碑推进（W0 试装 → W1 引擎 → W2 桌面应用 MVP → W3 闭环 → W4 稳定）。
> 仓库地址：`https://github.com/manchuyi0319/chuangxin-content-studio`（Private）
> **仓库只归所有者一人使用，不添加协作者**；同事只用软件，不需要 GitHub 账号、不克隆代码。

## 获取代码（仅开发者本人）

```bash
git clone https://github.com/manchuyi0319/chuangxin-content-studio.git
```

---

## 它是什么

| 项 | 说明 |
|---|---|
| 形态 | Windows 桌面应用（单个窗口 + 系统托盘常驻），双击 exe 即用；不打开浏览器、不占端口、不连服务器 |
| 人做什么 | 打开「今日发布」，逐项复制标题 / 正文 / 话题 / 首评，下载视频，贴到各平台网页发布，回来勾「已发布」；约 10–15 分钟/天 |
| 机器做什么 | 每天 06:30 起自动：数据回流 → 选题定稿 → 脚本与各平台文案 → 三条渲染线（直播切片 / 主题成片 / 图文卡）→ 后处理（片头尾、水印、AI 标识、平台规格）→ 6 项质检（不过自动重做）→ 上架「今日发布」 |
| 不做什么 | 不自动发布、不模拟登录、不自动填表；不承诺就业或收益；不虚构价格与优惠 |
| 数据 | 全部在应用目录 `workspace/` 内（SQLite + 文件），拷走整个文件夹即迁移；不上传任何服务器 |

## 环境要求（运行）

- Windows 10 1809+ 或 Windows 11（依赖系统自带 WebView2 内核；Win7 / Win8 不支持）
- 常开、内存 ≥ 16GB；不需要 GPU
- 首次运行需联网调用大模型 API（Key 在本机设置页填写，不入库）
- 可选外部引擎（切片 / 成片 / 数据采集）由安装说明单独部署到 `engine/`，不随源码入库

## 环境要求（开发）

- Python 3.11
- FFmpeg（放入 `engine/ffmpeg/` 或系统 PATH）
- Node.js ≥ 22.5（仅数据采集引擎需要）+ Chrome
- 依赖安装与启动命令在代码落地后补充于 `docs/` 与 `scripts/`

## 目录结构（规划）

```
app/           桌面壳：pywebview 窗口、托盘、通知、内置调度、更新入口、JS<->Python 桥
  web/         界面静态资源（index.html / app.js / style.css）
core/          薄引擎：素材库索引、选题池、脚本与文案、渲染调度、质检闸门、数据回流、发布包装配、更新客户端
engine/        外部引擎（不入库）：autoclip / mpt / maitian / ffmpeg，各自锁定版本
updater/       独立更新器源码 → 打包为 updater.exe（单文件、无第三方依赖）
workspace/     用户数据（不入库）：config.json、素材库、outbox、data/ops.sqlite、logs、backups、updates/
scripts/       构建、打包、发版脚本
docs/          开发文档与安装说明
```

应用根目录另有 `version.json`（`{"version":"x.y.z","build":"日期"}`），打包时写入，用于判断版本。

## 分发与安装（发版后）

当前尚未产出首个可安装版本。发版后**不走 GitHub 权限分发**：你自己登录 GitHub，在 Releases 下载 `创芯内容台-vX.Y.Z-win64.zip`，用企业微信 / 网盘 / U 盘发给使用人；使用人不需要账号、不需要克隆。

1. 解压到本机固定目录（例如 `D:\Apps\创芯内容台\`），**不要**放在桌面或下载文件夹。
2. 双击 `创芯内容台.exe`。
   - 程序未购买代码签名证书，首次运行 Windows 会提示「已保护你的电脑 / 未知发布者」：点 **更多信息 → 仍要运行**；杀毒软件若误报，选择信任 / 允许即可。
   - 首次启动会生成 `workspace/` 目录；在「设置」里填写模型 API Key、引擎路径与账号信息。
3. 需要开机自启：在「设置」里打开开关（默认开启）。

## 自动更新（程序自己覆盖旧版本）

更新包就是发版 zip（`创芯内容台-vX.Y.Z-win64.zip`），根目录内含两份清单：

- `update.json`：`version` / `build` / `published_at` / `notes` / `min_version`（兼容的最低旧版）
- `files.sha256`：包内每个文件的 SHA-256

程序把更新包变成新版，**使用人不用手工替换文件**。两种投递方式，任选：

| 方式 | 怎么用 | 适合 |
|---|---|---|
| **收件箱投递**（零配置） | 把收到的 zip 拖进应用窗口，或丢进 `workspace\updates\inbox\`；程序 10 秒内发现 → 校验 → 空闲时自动覆盖并重启 | 少量电脑、你手工转发安装包 |
| **共享目录**（多机全自动） | 你把 zip 放进一个共享文件夹（企业微盘同步目录 / 坚果云 / 局域网共享 `\\server\...\更新\`）；同事在「设置 → 更新源」填一次该目录，程序每 5 分钟扫描，发现更高版本自动取回并应用 | 多台电脑、要“发了就全自动生效” |

规则（写进代码，不可配置放宽）：

- **只替换** `app/` `core/` `_internal/` `创芯内容台.exe` `version.json`；**不动** `engine/` 与 `workspace/`（素材、数据、配置、Key、outbox 全部保留）。
- **校验**：`files.sha256` 逐文件比对；版本号必须严格大于当前版本；低于 `min_version` 或清单不完整一律拒绝并告警。
- **不打断生产**：有渲染 / 质检任务运行时只下载不应用，任务结束立即应用；空闲时默认自动应用（设置里可选「仅手动」）。
- **失败可退**：应用前把旧版文件备份到 `workspace\updates\rollback\`；覆盖失败或新版本连续 2 次启动异常，自动还原旧版并重启，日志写 `workspace\logs\updater.log`。
- **已应用记录**：`workspace\updates\state.json`，防止重复应用 / 反复重启。
- **数据迁移**：新版本若改了数据库结构，启动时按 `core/migrations/` 顺序迁移，迁移前自动备份 `workspace\backups\pre-update-<版本>-<时间>.db`，失败回滚。
- **暂停**：`update.json` 里 `"paused": true` 停发；新版有问题就发更高版本或把共享目录里的包撤下。
- 升级前仍是旧版可用状态；**换电脑** = 拷走整个目录。

> 升级到“自动更新”的过渡：首个带自动更新的版本（v0.2.0 起）仍需手工覆盖一次；之后全部自动。没有自动更新入口的旧版，直接解压覆盖 `app/` `core/` `_internal/` `创芯内容台.exe`，保留 `workspace/`。

## 开发约定

- **分支**：`main` 保持随时可运行；改动走短分支 `feat/xxx`、`fix/xxx`，合并前自测。
- **提交**：一次提交只做一件事；提交信息写清「为什么」。
- **发版**：合并到 `main` → 打 tag `vX.Y.Z` → `scripts/release` 构建 zip（写入 `version.json` / `update.json` / `files.sha256`）→ 上传 Releases → 把 zip 发同事或放入共享目录。**版本号必须递增**，坏包不得进入共享目录。
- **严禁入库**：`workspace/`（含 Key、账号数据、素材）、`engine/` 第三方二进制、素材视频、客户资料、任何内部报价 / 渠道 / 成本文档、`.env` 与密钥文件。
- **红线（写进代码评审）**：不实现自动发布 / 模拟登录 / 自动填表；不绕过平台风控；质检闸门不允许提供静默放行开关；AI 生成内容必须带显式标识与声明；对外价格只从 `workspace` 口径配置读取，不硬编码；更新器不得覆盖 `workspace/` 与 `engine/`。
- **许可证**：MIT（见 LICENSE）。

## 参考

- 桌面端技术选型：Python 3.11 + pywebview（WebView2）+ PyInstaller onedir；独立更新器 `updater.exe`（PyInstaller onefile，仅标准库 + robocopy）
- 复用开源引擎（MIT）：AutoClip（切片）、MoneyPrinterTurbo（成片）、麦田 L1（只读数据采集）；各自锁定 tag，升级走「试装 3 条 → 回归通过 → 才换」
