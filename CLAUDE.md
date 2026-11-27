# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

CetDevelopmentKit 是一个基于 Qt 5.15.2 (MinGW 32-bit) 的 Windows 桌面开发集成工具包，当前版本 V2.7.0，归属 CetXiyuan 公司。主要功能：
- **EC200U 差分包制作**：生成 EC200U 模块的 OTA 差分升级包
- **ADB 设备数据打包导出**：通过 ADB 连接 Android 设备并打包导出数据

## 构建方式

支持两种构建方式（均有对应的 build 目录）：

**QMake（推荐）：**
```
# 在 Qt Creator 中打开 CetDevelopmentKit/CetDevelopmentKit.pro
# 选择 Desktop Qt 5.15.2 MinGW 32bit - Release 构建套件
```

**CMake：**
```
# 在 Qt Creator 中打开 CetDevelopmentKit/CMakeLists.zip 解压后的 CMakeLists.txt
```

构建输出目录：
- QMake: `CetDevelopmentKit/build/build-QMake-CetDevelopmentKit-Desktop_Qt_5_15_2_MinGW_32bit-Release/`
- CMake: `CetDevelopmentKit/build/build-CMake-CetDevelopmentKit-Desktop_Qt_5_15_2_MinGW_32bit-Release/`

## 打包发布

1. 将编译产物复制到 `CetDevelopmentKit-Release/` 目录（已包含所有 Qt 运行时 DLL）
2. 使用 Inno Setup 打开 `CetDevelopmentKit-Setup/CetDevelopmentKit.iss` 编译生成安装包
3. 安装包输出到 `CetDevelopmentKit-Setup/Output/`，默认安装路径为 `D:\Program Files (x86)\CetXiyuan\CetDevelopmentKit`

## 版本管理

版本号统一在 `CetDevelopmentKit/version.h` 中维护：
- `VER_MAJOR` / `VER_MINOR` / `VER_MICRO`：三段式版本号
- `RELEASE_DATE`：采用内部编码格式，如 `(CXYQK5152.CDPK270.GA32)`
- `IS_RELEASE_VERSION`：1 为正式版，0 为补丁版（补丁号由 `PATCH_PACKET` 指定）
- 发布时同步更新 `CetDevelopmentKit-Setup/CetDevelopmentKit.iss` 中的 `MyAppVersion`

## 架构说明

### 插件系统

插件管理由 `CetToolPluginContext` 统一封装（头文件在 `mainwindow/`，实现在 `CetToolDLLs` 仓库）。

应用运行时从以下路径加载功能插件（`.dll`）：
1. 优先从 `D:/Program Files (x86)/CetXiyuan/CetToolDLLs/plugins/` 加载
2. 若不存在则从 `./plugins/` 加载（Release 目录下的 `plugins/` 子目录）

插件通过纯虚接口类定义契约，位于 `CetDevelopmentKit/interfaces/`：

| 接口文件 | 插件 DLL | 用途 |
|---|---|---|
| `cetlicenseinterface.h` | `CetLicensePlugin.dll` | 授权激活（绑定 `PRODUCT_NAME` 产品固钥，支持 Ed25519 签名验证） |
| `cetupdateinterface.h` | `CetUpdatePlugin.dll` | 在线更新检测（支持 2 位数版本号） |
| `cetlogmanagerinterface.h` | `CetLogManagerPlugin.dll` | 日志管理窗口 |
| `cetprogressinterface.h` | `CetProgressPlugin.dll` | 进度显示 |

`CetProductWizard.dll` 位于 `CetDevelopmentKit/libs/`，编译时隐式链接，运行时由 `CetToolPluginContext` 做 SHA256 哈希校验（对 `CetLicensePlugin` / `CetUpdatePlugin` / `CetProgressPlugin` 亦做 SHA256 校验）。`CetToolPluginContext` 的源码位于 `CetToolDLLs` 仓库，通过 `INCLUDEPATH += $$PWD/../../CetToolDLLs` 引入。

### 许可证激活逻辑

启动后 **5 秒**由宿主（`CetToolPluginContext`）执行一次本地许可检查（`QTimer::singleShot(5000)`），此后激活状态完全由插件信号（`authorizationChanged`）驱动。许可插件（`CetLicensePlugin`）自身做远程授权轮询：**首轮 5~15 秒随机**（`genRandomMs(5,15)`，错峰防多设备同时上电），之后**每 10~15 分钟随机**（`genRandomMs(600,900)`，非同时间隔、非指数退避）；授权被**拒绝（Denied）为终态，停止轮询**。未激活时主界面 `centralWidget` 被禁用。激活以 `PRODUCT_NAME`（= `APP_NAME` + 主版本号 + 次版本号 + `"0"`，如 `CetDevelopmentKit270`）作为产品 ID。许可 3.0 引入 Ed25519 签名验证和临时授权支持。

### 功能模块结构

每个功能模块（`modules/ec200u/`、`modules/adb/`）是独立的 `QWidget` 子类，通过 `.pri` 文件引入，共享主窗口的 `QProcess` 和 `QPlainTextEdit` 实例。模块对外暴露两个接口：
- `startCommand()`：返回要执行的命令行字符串
- `recvHandle(data)`：处理进程标准输出（用于解析进度等）

配置持久化使用 `QSettings`，INI 文件路径为 `Configs/AppMaster.ini`。

## HTML 文档要求

### 1. 样式统一
- **页面主体**：白色（`#ffffff`）或浅灰色背景（`#fafafa`），深色文字（`#1e2a3e` 或 `#3b3f46`），禁止深色或黑色背景。
- **代码块**：使用深色背景（推荐 `#1e1e1e`、`#282c34` 或 `#2d2d2d`），搭配语法高亮（关键字、字符串、注释、函数名等使用对比鲜明的亮色）。
- **表格、引用、列表**：保持浅色系，使用柔和的边框和底色（如 `#f6f8fa` 背景，`#e2e8f0` 边框）。
- 页面最大宽度 `1000px`，居中显示，移动端自适应；代码块支持横向滚动（`overflow-x: auto`）。

### 2. 语法高亮
- 必须支持至少以下语言：C、C++、Python、Bash、JavaScript、Markdown、JSON、YAML。
- 推荐使用 **highlight.js** 或 **Prism.js**，并加载对应语言插件。若使用纯 CSS 方案，需覆盖常见 token 类型。
- **重要**：highlight.js 的深色主题 CSS（如 `atom-one-dark`）会覆盖所有 `code` 元素的背景色，导致行内代码也变成深色背景。必须对行内代码加 `!important` 强制覆盖：
  ```css
  #doc-content code:not(pre code) {
    background: #f0f4f8 !important;
    color: #c7254e !important;
  }
  ```
- **重要**：highlight.js 无法识别的语言（如 `.pro`、`.iss` 等）不会着色，代码块文字会继承深色主题的暗色，在深色背景上看不清。必须为 `pre code` 设置默认浅色文字：
  ```css
  #doc-content pre code {
    color: #abb2bf;  /* 默认浅灰，hljs 着色后会覆盖此值 */
  }
  ```

### 3. 一键复制全文
- 每个 HTML 文档顶部或右上角有一个 **[Copy]** 按钮。
- 点击按钮复制**整个文档的正文纯文本**（不含按钮、页脚、YAML Frontmatter 等界面元素，但保留段落结构、列表符号、代码块内的缩进与换行）。
- 复制成功后显示短暂提示（如"✅ 已复制全文"），提示浮层需位于页面底部中央，2 秒后自动消失。

### 4. 代码块独立复制
- 每个 `<pre><code>` 代码块右上角增加一个小型"📋 复制"按钮。
- 点击仅复制该代码块内的文本内容，不影响其他内容。
- 如果无法为每个代码块生成独立按钮，则至少保证全文复制时代码块格式完整（不会丢失缩进或变成连续文本）。

### 5. 修复与优化
- 自动修复常见 Markdown 格式错误：
  - 标题 `#标题` → `# 标题`
  - 列表 `-条目` → `- 条目`
  - 代码块标记未闭合时补全
- 忽略 YAML Frontmatter（`--- ... ---` 块），不显示在正文中；但将其中的 `title` 字段值用于 HTML `<title>` 标签。
- 相对路径资源（如图片）需转换为有效路径，或将图片复制到输出目录并更新引用。
- 每页底部添加一行：`📄 文档转换 · 笔名 CetXiyuan`。

### 6. 输出格式与编码
- 使用 `UTF-8` 编码，文档类型为 `<!DOCTYPE html>`。
- **单个 `.md` 文件**：直接输出完整的 HTML 代码。
- **多个 `.md` 文件**：输出一个独立的 **Python 脚本**（依赖 `markdown` 和 `pygments` 或 `highlight.js` 的本地库），该脚本读取所有 `.md` 文件，按上述要求生成对应的 `.html` 文件。
- html文档统一保存到 `docs/html/` 目录下。
- 若 Markdown 中包含本地图片，脚本须将图片复制到 `docs/html/assets/` 并更新引用路径（保留相对目录结构）。

---

## 🔍 全量审核协议（DoD · 最终版 2026-11-27）

> **触发词**：用户说「**全量审核 / 全量检验 / 审核所有文档 / 一次做完**」时，**严格按本协议执行**——用于终结「每次审核都能找到新问题」的循环。
> **本项目事实来源（SSOT）只有源码**：`CetDevelopmentKit/version.h`、`mainwindow/mainwindow.cpp`、`CetToolDLLs/CetToolLibs/CetProductWizard/cettoolplugincontext.cpp`、`CetToolDLLs/cettooldlls_hashes.h`、`CetDevelopmentKit-Setup/CetDevelopmentKit.iss`、各模块 `.cpp`/`.ui`。
> **文档、README、CLAUDE.md、CHANGELOG 之间相互引用的一律不可作为事实来源。**

### 三个铁律

1. **闭集维度**——审核维度**固定、封闭**（下表 7 项），**不新增视角**。不在这 7 项里发现的叫「**新决策**」，不叫「新问题」，**单列**。
2. **先审后改**——第一轮**只产出问题清单**（文件:行号 + 严重度），**不改文件**；用户确认后再改。**不得边审边改**——改动本身会制造新的"改了 A 没改 B"。
3. **问题沉淀**——**机器可查**的 → 写进 `docs/doc_check.py`（永久堵死）；**判断类**的 → 写进下方「审核冻结表」（冻结后可复现）。

### 固定维度（7 项 · MECE · 标注层级）

| # | 维度 | 层级 | 判定内容 |
|---|------|:----:|----------|
| ① | **版本·发布一致** | 🖥️机器 | 从 `version.h` 推导 → `.iss(MyAppVersion)` / `README.md` / `CLAUDE.md` / `docs/*.md` / `CHANGELOG.md` **同一版本** |
| ② | **md↔html 配对** | 🖥️机器 | `docs/*.md` ↔ `docs/html/*.html` 一一对应，html 不旧于 md |
| ③ | **内链·资源** | 🖥️机器 | `docs/*.md` 相对链接目标必须存在 |
| ④ | **格式完整性** | 🖥️机器 | 表格列数一致、代码块 ``` 成对闭合 |
| ⑤ | **旧值残留** | 🖥️机器 | `STALE_TOKENS`：旧版本号 / 旧 `RELEASE_DATE` / 旧 `PRODUCT_NAME` |
| ⑥ | **文档↔源码事实** | 🧠人工 | 激活时序 / 插件清单·SHA256 / IID / 配置键名 / 接口签名 / 构建方式——**回源码核** |
| ⑦ | **跨文档一致** | 🧠人工 | 同一事实跨文档是否冲突（版本/时序/路径/名称） |

### 两层治理（"最终版"的力学保证）

- **🖥️机器层（维度 ①–⑤）** → 全部由 `python docs/doc_check.py` 保证，**永远必须为 0**。脚本 `✅ 通过` = 这 5 维**永久冻结**，无需人工重审。
- **🧠人工层（维度 ⑥–⑦）** → 脚本够不着，只能读源码。由**审核冻结表**冻结：每份文档记录"已核对的源码 + 核对日期 + 源码 git hash"；**仅当该文档或其映射源码 git 有改动时**才重开该行。

### 审核冻结表（= "最终版"的可证判据）

> 注：**锚点 = 该行源码树的「最后改动 commit」**（`CDK@` = `CetDevelopmentKit/` + `-Setup/`；`CTD@` = CetToolDLLs 相关源码）——**doc-only 提交不会改变它**，可直接比对。
> 复核判据：锚点未变 **且** 文档未改 → 该行无需重审。

| 文档 | 已核对的源码 | 核对日期 | 源码锚点（最后改动 commit） |
|------|--------------|----------|------------------------------|
| `docs/CetDevelopmentKit_架构设计.md` | version.h · mainwindow.cpp · cettoolplugincontext.cpp · cettooldlls_hashes.h · interfaces/*.h | 2026-11-27 | CDK@cebdea2 · CTD@cd34e9d |
| `docs/CetDevelopmentKit_API参考.md` | version.h · interfaces/*.h · modules/**/*.cpp | 2026-11-27 | CDK@cebdea2 |
| `docs/CetDevelopmentKit_维护者指南.md` | version.h · *.pro/*.pri · CetDevelopmentKit.iss | 2026-11-27 | CDK@cebdea2 |
| `docs/CetDevelopmentKit_构建与运行指南.md` | *.pro/*.pri · CetDevelopmentKit.iss | 2026-11-27 | CDK@cebdea2 |
| `README.md` · `CLAUDE.md` | version.h · CetDevelopmentKit.iss | 2026-11-27 | CDK@cebdea2 |

**"最终版"定义**：① `python docs/doc_check.py` → `✅ 通过`（机器层全清）；② 冻结表每一行的"文档"与"已核对源码"自核对日期起 **git 未改动** → **该行无需重审**。

**只有三种情况会合法地冒出"新问题"**：
1. **文件被改** → 机器层由脚本自动核；人工层对应行重开；
2. **冻结表尚缺行** → 补齐该行并一次性核完（这是"补做"，不是"重审"）；
3. **新决策**（不是问题，单列交用户拍板）。

> **反自欺条款（关键）**：对同一批**未改动**文件重跑同一维度却"又找到新的" = 上一轮**人工层没做完**（冻结表漏行）。**正确动作 = 补齐冻结表那一行**，而不是再来一轮人眼审核。
> 本协议不承诺"判断零成本"，只承诺"**判断有界、且冻结后可复现**"——这才是"不再每次又找到新的"的真正含义。

### 输出格式（固定）

```
一、问题清单（🔴/🟡）—— 每条 = 文件:行号 + 现状 + 应为 + 严重度
二、需你决策（单列，不算"问题"）
三、🟢 归档（不影响收尾）
四、本轮沉淀：机器层→补进 doc_check.py 的项 / 人工层→补进冻结表的行
五、收尾：清单条数 + 未闭环项 + 重跑结果
```

### 收敛判据

- **机器层**：`doc_check.py` 永远 0（改完重跑；冒新项 → 加进脚本，机器化）。
- **人工层**：冻结表每行都有日期且对应文件未改 → 收敛（冒新项 → 补冻结表行）。
- 二者都满足 = 收敛；否则写明"上一轮为什么漏"。

### 机器护栏（`docs/doc_check.py` 现覆盖 · 对应维度）

| 检查 | 维度 | 内容 |
|------|:----:|------|
| **A 版本一致性** | ① | version.h 推导 → `.iss` / `README` / `CLAUDE` / `docs` / `CHANGELOG` 同版本 |
| **B 旧值残留** | ⑤ | `STALE_TOKENS` + 旧 `PRODUCT_NAME` 残留 |
| **C md↔html 配对** | ② | 一一对应；md 比 html 新则提示重跑 `convert_to_html.py` |
| **D 内链有效性** | ③ | 相对链接目标存在 |
| **E 格式完整性** | ④ | 表格列数一致 + 代码块闭合 |
| **F 插件清单** | ⑥ 辅助 | 源码 `loadPlugin("X.dll")` 的插件名须在文档中被提及 |

### 自检清单（每次会话结束前）

```
□ 本次是否修改/新建/删除了 md 文件？
□ 如果是，对应 html 是否已同步（重跑 docs/convert_to_html.py）？
□ 运行 python docs/doc_check.py —— 输出 ✅ 通过 才算收尾
□ 是否改动了冻结表某行映射的源码？是 → 重开该行人工层核对
□ 关键事实（版本/时序/插件/IID）是否已回源码核（不得凭文档互引）
```
