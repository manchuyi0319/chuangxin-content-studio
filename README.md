# 创芯内容台 · chuangxin-content-studio

Windows 桌面端「自媒体内容自动化流水线」应用：**系统自动完成选题 → 脚本 → 剪辑 → 质检 → 数据回流，人只在应用里做最后一步「复制粘贴发布」**。

> 状态：方案已定稿，产品开发按里程碑推进（W0 试装 → W1 引擎 → W2 桌面应用 MVP → W3 闭环 → W4 稳定）。
> 私有仓库，仅限项目成员访问。
> 线上地址：`https://github.com/manchuyi0319/chuangxin-content-studio`（Private）

## 获取代码（开发者）

```bash
git clone https://github.com/manchuyi0319/chuangxin-content-studio.git
```

需先被仓库所有者加为 Collaborator（Settings → Collaborators）。**只使用软件的同事不需要克隆代码**，看下面「给同事：下载与安装」。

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
app/           桌面壳：pywebview 窗口、托盘、通知、内置调度、JS<->Python 桥
  web/         界面静态资源（index.html / app.js / style.css）
core/          薄引擎：素材库索引、选题池、脚本与文案、渲染调度、质检闸门、数据回流、发布包装配
engine/        外部引擎（不入库）：autoclip / mpt / maitian / ffmpeg，各自锁定版本
workspace/     用户数据（不入库）：config.json、素材库、outbox、data/ops.sqlite、logs、backups
scripts/       构建、打包、发版脚本
docs/          开发文档与安装说明
```

## 给同事：下载与安装（发版后）

当前尚未产出首个可安装版本。首个 Release 发布后按以下方式使用：

1. 打开本仓库的 **Releases** 页面，下载最新版本的 `创芯内容台-vX.Y.Z.zip`。
2. 解压到本机固定目录（例如 `D:\Apps\创芯内容台\`），**不要**放在桌面或下载文件夹。
3. 双击 `创芯内容台.exe`。
   - 程序未购买代码签名证书，首次运行 Windows 会提示「已保护你的电脑 / 未知发布者」：点 **更多信息 → 仍要运行**；杀毒软件若误报，选择信任 / 允许即可。
   - 首次启动会生成 `workspace/` 目录；在「设置」里填写模型 API Key、引擎路径与账号信息。
4. 需要开机自启：在「设置」里打开开关（默认开启）。
5. 升级：退出应用后，用新版本压缩包覆盖 `app/`、`core/`、`创芯内容台.exe`，**保留 `workspace/` 不动**；迁移到新电脑 = 拷走整个目录。

> 私有仓库，同事需先被加入仓库协作者（Settings → Collaborators），才能看到代码与 Release。

## 开发约定

- **分支**：`main` 保持随时可运行；改动走短分支 `feat/xxx`、`fix/xxx`，合并前自测。
- **提交**：一次提交只做一件事；提交信息写清「为什么」。
- **发版**：合并到 `main` → 打 tag `vX.Y.Z` → 构建 zip 上传到 Releases；Release 说明写清变更与已知问题。
- **严禁入库**：`workspace/`（含 Key、账号数据、素材）、`engine/` 第三方二进制、素材视频、客户资料、任何内部报价 / 渠道 / 成本文档、`.env` 与密钥文件。
- **红线（写进代码评审）**：不实现自动发布 / 模拟登录 / 自动填表；不绕过平台风控；质检闸门不允许提供静默放行开关；AI 生成内容必须带显式标识与声明；对外价格只从 `workspace` 口径配置读取，不硬编码。
- **许可证**：MIT（见 LICENSE）。

## 参考

- 桌面端技术选型：Python 3.11 + pywebview（WebView2）+ PyInstaller onedir
- 复用开源引擎（MIT）：AutoClip（切片）、MoneyPrinterTurbo（成片）、麦田 L1（只读数据采集）；各自锁定 tag，升级走「试装 3 条 → 回归通过 → 才换」
