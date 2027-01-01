<p align="center">
  <img src="docs/images/banner.png" alt="Flowey desktop pet banner" width="500">
</p>

<h1 align="center">FloweyPet</h1>

<p align="center">
  A Windows desktop pet starring Flowey from <i>Undertale</i> — built with Python + PyQt6.
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/platform-Windows-lightgrey.svg" alt="Windows">
</p>

<p align="center">
  <b><a href="#中文">中文</a></b> ・ <b><a href="#english">English</a></b>
</p>

---

## 中文

### 这是什么

FloweyPet 是一只住在你 Windows 桌面上的、话很多的 Flowey（《传说之下 / Undertale》）。点他、拖他，他会理你——有几百句手写台词、会记住你们的"关系进展"（连续陪伴天数、冷落、重逢等），还有点实际用途：内置番茄钟和喝水/吃饭/睡觉提醒，毕竟连 Flowey 都不想看你忘记喝水。

这是一个非官方的粉丝作品。Flowey 及原作角色、美术、音效的版权归 Toby Fox /《Undertale》所有。本仓库开源的是**代码**部分，非商业用途，详见下方[鸣谢与免责声明](#鸣谢与免责声明)。

### 功能

- **桌面陪伴**：可拖拽的桌宠，置顶开关，点击反应，待机动画（可关闭，改为静止）
- **Undertale 战斗菜单**：右键菜单仿照游戏的「战斗 / 行动 / 物品 / 存档点 / 仁慈」，点进分类再选具体功能
- **关卡模式**（3.6.0 起）：右键「战斗 → * 关卡模式」，教学关加 3 个关卡，有 FIGHT / ACT / ITEM / MERCY 四个按钮的完整回合制战斗，进度会存档，详见[关卡模式](#关卡模式)
- **无限模式（躲颗粒）**（3.5.0 起）：右键「战斗 → * 无限模式」就能和小花玩躲颗粒的无尽小游戏，三档难度，会记录你撑得最久的一局，详见[无限模式（躲颗粒）](#无限模式躲颗粒)
- **锁定**：锁定后鼠标直接穿透小花，玩游戏、看视频时不会误点；右键菜单和托盘都能锁定和解锁
- **窗口化游戏也能置顶**：开着置顶时，小花会一直待在窗口化游戏上面
- **大小调节**：7 档缩放（200 / 150 / 125 / 100 / 75 / 50 / 25%），都是整数倍，小花和对话框一起缩放；改大小后小花不会跑到屏幕外
- **调情系统**：专门的"调情"互动，带隐藏彩蛋，自己去发现吧
- **数百句台词**：登场、待机闲聊、点击反应、菜单台词、隐藏彩蛋，全部写在 `dialogue*.json` 里，改台词不用碰代码
- **番茄钟**：专注/休息时长可调，小花身上直接显示倒计时
- **会追讨的提醒**：喝水/吃饭/睡觉提醒，你要是只划掉不理他，他会分阶段继续追问
- **"记录"面板**：陪伴天数、点击/互动/调情次数、彩蛋收集进度、战斗最高纪录
- **游戏彩蛋**：检测到你打开 UNDERTALE / DELTARUNE 时会说话（只看进程名）
- **聊天**（3.4.0 起）：右键「行动 → 聊天」，打字回车就能跟小花说话，他一句一个对话框、一个表情地回你。需要你自己的 API key，见[3.4.0 更新内容](#340-更新内容)
- **一键更新**：有新版本时小花会告诉你，托盘里会出现"更新到 vX"，点一下就会自动下载、校验、替换并重启（从 3.3.0 起可用，见[升级到 3.3.0 与一键更新](#升级到-330-与一键更新)）
- **换版本不丢记录**：从 3.2.0 开始，设置和记录存放在固定位置，以后升级不用再手动搬

### 截图 / Screenshots（3.6.0）

<p align="center">
  右键菜单<br>
  <img src="docs/screenshots/menu.jpg" alt="右键菜单" width="420">
</p>

<p align="center">
  选关卡模式<br>
  <img src="docs/screenshots/level-mode-menu.jpg" alt="选关卡模式" width="420">
</p>

<p align="center">
  小花说话<br>
  <img src="docs/screenshots/flowey-talks.png" alt="小花说话" width="420">
</p>

<p align="center">
  躲子弹<br>
  <img src="docs/screenshots/rain.png" alt="躲子弹" width="420">
</p>

<p align="center">
  攻击条<br>
  <img src="docs/screenshots/attack-bar.jpg" alt="攻击条" width="420">
</p>

<p align="center">
  GAME OVER<br>
  <img src="docs/screenshots/game-over.png" alt="GAME OVER" width="420">
</p>


### 关卡模式

3.6.0 新增。和下面的无限模式不一样：这里不是一直躲，而是一场有剧情的回合制战斗，一共一个教学关加 3 个关卡。

- **怎么打开**：右键小花 →「战斗」→「* 关卡模式」。窗口会出现在小花的位置上，真小花藏进窗口里，你看到的就是窗口里的那朵小花；关掉窗口后他会回到原来的位置。「* 无限模式」是原来的躲颗粒（见下一节）。
- **教学关**：第一次打开先进教学关，小花教你"撞友谊颗粒"，不用按按钮、也不计死亡。教学关做完之后才会解锁第 1 关。
- **时间线选关**：教学关之后，每次打开都先进时间线，一行一关，通关一关才解锁下一关，通关过的会标上 ★ 和次数；用上下键或 W / S 选，空格或点一下进入。想重打已经通关的关也在这里选。
- **一回合怎么打**：每回合先选 FIGHT / ACT / ITEM / MERCY，再进小框躲颗粒。FIGHT 要按准攻击条；ACT 可以查看、威胁、调情；ITEM 里能吃东西回血；MERCY 要等小花"心软"之后才有用。小花一共分三个阶段，台词和弹幕都会变，具体怎么打赢，自己去试吧。
- **红心**：鼠标和 WASD / 方向键都能控制；每一关的血量不同（第 1 关 20 点，第 2、3 关 30 点）。颗粒颜色和无限模式一样（白 / 蓝 / 橙 / 绿），小花第一次放出新颜色时会讲规则。
- **存档**：进度（教学关做没做完、解锁到第几关、每关通关次数、死亡次数等）保存在 `stats.json` 的 `level_progress` 里，关掉小花再打开还在。死了可以点「再来一次」，关掉窗口也行，下次回时间线再进。
- **可以拖边角放大窗口**：关卡窗口是一整块黑窗口，鼠标放到窗口的边或角上会变成缩放光标，按住拖就能等比例放大 / 缩小，方便在大屏幕上看清楚。
- **和无限模式的区别**：无限模式是一直躲、比谁撑得久，有三档难度和最高纪录；关卡模式有剧情和台词、有血条和回合、有存档，没有纪录榜。两个模式的颗粒和招式有一部分是共用的，但关卡模式里的小框更小、招式是按框重新摆过的，数值和无限模式互不影响。

### 无限模式（躲颗粒）

右键小花 →「战斗」→「* 无限模式」，就能和小花玩一个躲颗粒的小游戏：一直躲，躲到撑不住为止（无尽模式）。

- **怎么开始**：战斗窗口会出现在小花旁边，颗粒从小花那个方向打过来。先选难度：`* 一级`、`* 二级`、`* 三级`（上下键或 W / S 选，也可以用鼠标点），按空格，或者点某一行，就开始。小花会记住你上次选的难度。想退出，按 Esc 或点右上角的 ×。
- **怎么玩**：用鼠标，红心会追着光标跑（有速度上限，不会瞬移）；也可以用 WASD / 方向键。你有 20 点血，被打中会扣血，之后有 1 秒无敌。红心变蓝的时候会往下掉，用空格 / 上键 / 点击起跳。按 P 或 Esc 暂停；窗口失去焦点（比如你点了别的窗口）时会自动暂停，回来点一下窗口或按空格 / P 继续。
- **颗粒的颜色**：
  - **白色**：碰到就扣血。
  - **蓝色**：别动就不扣血，碰到时你在动才会扣血。
  - **橙色**：要一直动才不扣血，碰到时你停着不动才会扣血。
  - **绿色**：回血。从上面慢慢落下来的那种回 2 点，带着几颗白色护卫从侧面飘过来的那种回 3 点。
- **越撑越难**：撑得越久，花样越多（一共 17 种），颗粒也越快；每隔一段时间有喘口气的空档，血不满时会送来绿色颗粒。
- **纪录**：三档难度各记一个最高的坚持秒数，在右键 →「物品 → 记录」里看；关掉小花再打开也还在。
- **声音**：战斗里的音效（被打中、回血、红心变蓝、心碎）和被打倒后的 game over 音乐，受「存档点 → 静音」和「音量」管，打开静音时正在放的音乐会立刻停。战斗菜单里选择、确认时的"嘀 / 咔"，受「存档点 → 界面音效」开关管。
- **战斗中的小花**：他在专心看你躲，不理你的点击、拖动和右键，也不会随机闲聊；他会在战斗里说话（开局、被打中、撑过 1 / 5 / 10 分钟、被打倒、破纪录），台词在 `dialogues_battle.json` 里，可以直接改。隐身、锁定、退出小花时，战斗窗口会自动关掉。

### 3.6.1 更新内容

- **修复**：元旦、圣诞当天，每次点击小花都说节日台词。现在每天只说一次，重启后也不会重复
- **修复**：0:00、3:33 的彩蛋台词，在那一分钟内每次点击都会重复出现。现在每天只说一次

### 3.6.0 更新内容

- **新增「关卡模式」**：右键「战斗 → * 关卡模式」。一个教学关加 3 个关卡，完整的回合制战斗（FIGHT / ACT / ITEM / MERCY）、小花三个阶段的台词和弹幕、时间线选关、进度存档。玩法见[关卡模式](#关卡模式)
- **原来的「战斗」改叫「无限模式」**：玩法、数值、纪录都没变，现在在「战斗」的二级菜单里，和关卡模式并列
- **关卡窗口可以拖边角放大**：等比例缩放
- **关卡里的话和叙述有了说话声**：小花说话、旁白打字时有对应的声音

### 3.5.0 更新内容

- **新增「战斗」（躲颗粒无尽模式）**：17 种花样、两种回血（从上面落下的回 2，带护卫的回 3）、三档难度（一级 / 二级 / 三级）、最高纪录、战斗音效和 game over 音乐、战斗里小花会说的台词。玩法见[战斗（躲颗粒）](#无限模式躲颗粒)
- **"记录"面板新增战斗纪录**：三档难度各一行
- **隐私说明更新**：[联网与隐私](#联网与隐私)里补充了 API 聊天的说明

### 3.4.1 更新内容

- **修复**：聊天回复的第一句有时字还没打完就被切到下一句
- **改进**：聊天回复每句打完后，他会按这句的长短停一会儿再换下一句。想调快慢，可以在 config.json 的 api_chat 里改 `read_pause_base_ms`、`read_pause_per_char_ms`、`read_pause_min_ms`、`read_pause_max_ms`（单位毫秒，改之前先从托盘退出小花）

### 3.4.0 更新内容

- **小花能聊天了**：右键「行动 → 聊天」打开输入框，打字后回车发送，Esc 或输入框右边的 × 关闭。他会一句一个对话框、一个表情地回你，记得最近 6 轮对话（只存在内存里，退出小花就忘了）
- **存档点新增「API 设置」**：聊天需要你自己的 API key。默认用 DeepSeek，也可以填其他 OpenAI 兼容服务商的地址（必须以 `https://` 开头）和模型名。保存时小花会试连一次，告诉你填对没有；没配 key 时，他只会让你去存档点接 API
- **怎么拿 DeepSeek 的 key**：去 [DeepSeek 开放平台](https://platform.deepseek.com/api_keys)注册、充值、创建 key，然后粘贴进「API 设置」面板。聊天的费用从你自己的账户扣，和作者无关
- **防误刷**：两句话之间至少隔 3 秒，10 分钟内最多 80 句
- **修复**：表情名写错时小花会没有脸，现在会退回默认表情

### 3.3.0 更新内容

- **一键自动更新**：托盘里出现"更新到 vX"时点一下，后台下载更新包、校验、替换程序文件并重启；任何一步失败都会保持旧版可用（下载、校验或解压失败时打开下载页，替换中途失败会自动回滚到旧版）
- **大小改为 7 档整数倍**：200 / 150 / 125 / 100 / 75 / 50 / 25%，旧设置会自动吸附到最近的一档；改大小后小花会被夹回屏幕内
- **不再跟随 Windows 的小数缩放**（125%、150% 等）：修复像素字体在这些缩放下被切掉的问题，包括"记录"面板里的字被切
- **新的调情台词**：分层改为 1 / 2-25 / 26-70 / 71+，第四档会显示真实的调情次数。**3.3.0 起调情次数清零一次**
- **新增更新相关的台词**：下载、更新中、更新完成、更新失败等
- **修复反作弊误判"篡改"**：以前正常玩很久以后，点击数可能被误判成"被改过"并被打回旧数字；现在每次点击都会同步备份，老用户升级后会自动对齐一次

### 截图

<p align="center">
  <img src="docs/images/showcase_menu.png" alt="右键菜单" width="380"><br>
  <sub>右键菜单</sub>
</p>

<p align="center">
  <img src="docs/images/showcase_stats.png" alt="记录面板" width="480"><br>
  <sub>"记录"面板</sub>
</p>

<p align="center">
  <img src="docs/images/showcase_reminder.png" alt="提醒设置面板" width="480"><br>
  <sub>提醒设置面板</sub>
</p>

### 系统要求

- Windows 10 / 11，64 位
- 打包好的版本不需要安装 Python 或任何运行环境
- 只有从源码运行时才需要 Python 3.9+（见[从源码运行](#从源码运行)）

### 下载使用

1. 在 [Releases 页面](../../releases/latest)下载最新的 zip。
2. 解压到任意位置。
3. 双击 `FloweyPet.exe`。

右键点小花打开菜单，右键托盘图标也有常用功能。

### 从旧版本升级（3.1.1 及更早）

旧版本把设置和记录（`config.json`、`stats.json`）放在 exe 旁边，3.2.0 开始改放到固定位置。新版第一次打开时会自动把旧记录搬过去，前提是它能找到旧文件：

- **方法一：解压覆盖。** 先从托盘退出旧版小花，再把新版解压到旧版所在的文件夹里覆盖。打开后记录自动搬好。
- **方法二：解压到新文件夹。**
  - 如果旧版开着"开机自启"，新版会顺着它找到旧文件夹，自动搬好。
  - 如果没开，把旧文件夹里的 `config.json` 和 `stats.json` 复制到新版 `FloweyPet.exe` 旁边，再打开小花。已经先打开过也没关系：退出小花、放好文件、重新打开就行，这期间产生的新记录会先自动备份一份。

旧文件只会被复制，不会被删除或修改。这次升级之后，以后的新版本就不需要再手动做任何事了。

旧版本还会在 `C:\FloweyPet\` 里写日志，换上新版后这个文件夹可以直接删掉。

### 升级到 3.3.0 与一键更新

- **从 3.2.0 升到 3.3.0 需要手动下载一次**：3.2.0 还没有一键更新。在 [Releases 页面](../../releases/latest)下载新版 zip，退出旧版小花后解压覆盖，或解压到新文件夹都行；设置和记录在 `%APPDATA%\FloweyPet`，不会丢。
- **从 3.3.0 起**：托盘出现"更新到 vX"时点一下即可。小花会在后台下载更新包，用 `version.json` 里的 SHA256 和大小校验，通过后才退出并替换程序文件，然后自动重新打开新版。
- **失败了怎么办**：下载、校验或解压失败时，会保持当前版本不动并打开下载页，你可以手动更新；替换文件中途出错或被打断（比如断电），会自动回滚到旧版。
- **安装位置**：建议不要把小花装在 `Program Files` 这类需要管理员权限的文件夹里，否则小花没有权限替换自己，"更新到 vX"只会打开下载页，需要手动更新。放在桌面、文档或自己建的文件夹里就可以。

### 杀毒软件误报

打包好的 exe 是用 PyInstaller 做的，没有数字签名，少数杀毒软件可能会误报。所有代码都在这个仓库里公开，可以自己检查；不放心的话也可以[从源码运行](#从源码运行)。

### 联网与隐私

- 小花的联网行为有三种：
  - **检查更新**：定期读取本仓库里一个公开的 `version.json`，看有没有新版本。请求里除了版本号不带任何信息。
  - **一键更新**：只有你点了托盘里的"更新到 vX"才会发生。小花会从本仓库的 GitHub Releases 下载更新包，用 `version.json` 里的 SHA256 和大小校验完整性，通过后才会替换程序文件。你不点，就不会下载，也不会替换任何东西。
  - **API 聊天**（3.4.0 起）：只有配了 key 之后，你给小花发消息，或者在「API 设置」面板里点保存时才会联网。发出去的是：你打的话、小花的人设（`persona.md`）、最近几轮对话、现在几点、陪伴了几天，以及程序自己加的几条回复格式要求。这些直接发到你自己填的服务商地址（默认是 DeepSeek），不经过作者的任何服务器；只使用 https。**不用聊天就不会发送任何内容。**
- 聊天的费用和发出去的内容怎么被处理，以你选的服务商（例如 DeepSeek）的收费规则和隐私政策为准。作者收不到任何数据。
- 除了上面这三种，小花不上传任何东西；API 聊天发出的内容只会发给你选的那个服务商。
- 你的 API key 存在 `%APPDATA%\FloweyPet\api_key.txt`，是纯文本，不在 `config.json` 里。请不要把这个文件发给别人。想删掉，在「存档点 → API 设置」里点「删除钥匙」即可。
- 聊天内容不会保存到任何文件，退出小花就忘了。日志里不记聊天内容，也不记 key。
- 更新时会在安装目录里留下 `.update_backup`（上一版的备份）和 `.install_manifest.json`（本次安装的文件清单）。你的设置和记录存放在 `%APPDATA%\FloweyPet`，更新不会碰它。
- 不想联网的话，在右键菜单「存档点 → 检查更新」里关掉更新检查，并且不要配置 API key 即可。
- 游戏彩蛋只在本机读取正在运行的**进程名**，不读窗口标题、窗口内容，也不截图。
- 另外，个别隐藏彩蛋会在本机扫一遍可见窗口的标题，只为看有没有别的桌宠程序在运行（找「桌宠」「shimeji」之类的关键词）。只在本机比对，不存储，也不发送。

### 数据存放在哪

| 内容 | 位置 |
|---|---|
| 设置、记录 | `%APPDATA%\FloweyPet\`（`config.json`、`stats.json`） |
| API key | `%APPDATA%\FloweyPet\api_key.txt`（纯文本，不要发给别人） |
| 日志 | `%APPDATA%\FloweyPet\logs\`（更新过程记在 `update.log`） |
| 更新备份和安装清单 | 安装目录里的 `.update_backup\`、`.install_manifest.json` |
| 开机自启 | 注册表 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` 下的 `FloweyPet` |
| 反作弊用的点击数备份 | 注册表 `HKCU\Software\FloweyPet` |

想彻底重置，退出小花后删掉 `%APPDATA%\FloweyPet` 文件夹即可。

### 从源码运行

环境要求：Python 3.9+，Windows。

```powershell
pip install -r requirements.txt
python main.py
```

从源码运行时，设置和记录放在仓库里的 `dev_data/` 文件夹（已被 git 忽略），不会影响打包版的数据。

运行测试：

```powershell
python tools/run_tests_isolated.py
```

### 打包

```powershell
python -m PyInstaller FloweyPet.spec --noconfirm
```

产物在 `dist\FloweyPet\`。台词 JSON 已经写在 spec 里，会自动放到 exe 旁边，不需要手动复制。

### 目录结构

```
src/               应用代码（台词引擎、番茄钟、提醒、界面、更新检查……）
assets/            美术素材、字体、音效
dialogue*.json     台词（打包后在 exe 旁边，可以直接改）
stats_roast.json   "记录"面板的吐槽台词
persona.md         聊天时小花的人设（打包后在 exe 旁边，可以直接改）
main.py            程序入口
FloweyPet.spec     打包配置
tools/             测试运行脚本
```

### 鸣谢与免责声明

- 《Undertale》与 Flowey 由 Toby Fox 创作。本项目是非官方粉丝作品，与 Toby Fox 无关，也未获得其背书。
- 角色美术、战斗界面的图片和音效（含 game over 音乐）以及部分其他音效改编自《Undertale》原作，仅用于本粉丝项目，版权归原作者所有。
- 菜单音效来自《Undertale》同人免费素材包，感谢为《Undertale》为爱发电的同人创作者们，感谢b站用户事牢梓喵提供select音频和存档音频。
- 关卡模式（3.6.0）用到的素材同样来自《Undertale》，版权归 Toby Fox 所有，本项目不商用：对话用的白色气泡、GAME OVER 大字、小花说话声（`snd_floweytalk1` / `snd_floweytalk2`）、叙述文字的打字声（`snd_txt2`）。
- 关卡里的"意大利面"是对 Papyrus 的致敬（梗），不是原作素材。
- 字体：
  - [Fusion Pixel](https://github.com/TakWolf/fusion-pixel-font)，作者 TakWolf，SIL Open Font License 1.1，许可证见 `assets/fonts/FUSION-PIXEL-LICENSE.txt`
  - [DSEG7](https://github.com/keshikan/DSEG)，作者 keshikan，SIL Open Font License 1.1，许可证见 `assets/font/DSEG-LICENSE.txt`
- 本仓库的**代码**以 MIT 协议开源（见 [LICENSE](LICENSE)），但这不代表对《Undertale》角色、美术、音效的任何授权。请不要将这些素材用于商业用途。

---

## English

### What is this

FloweyPet is a small, chatty Flowey (from *Undertale*) who lives on your Windows desktop. Click him, drag him around, and he'll talk back — with hundreds of hand-written lines, a relationship that evolves with you (streaks, neglect, reunions), and a genuinely useful side: a Pomodoro timer and water/meal/sleep reminders.

This is an unofficial fan project. Flowey and all original characters, art and sounds belong to Toby Fox / *Undertale*. This repository releases the **code** under an open-source license for non-commercial use — see [Credits & disclaimer](#credits--disclaimer).

### Features

- **Desktop companion** — draggable pet, always-on-top toggle, click reactions, idle animation (can be switched to a still frame)
- **Undertale battle menu** — the right-click menu follows the game's FIGHT / ACT / ITEM / SAVE / MERCY layout
- **Level mode** (from 3.6.0) — right-click → 战斗 → 关卡模式: a tutorial plus 3 levels of a full turn-based battle (FIGHT / ACT / ITEM / MERCY) with a saved progress; see [Level mode](#level-mode)
- **Endless mode (dodge the pellets)** (from 3.5.0) — right-click → 战斗 → 无限模式 starts an endless dodging game with Flowey, three difficulty levels and a best-time record; see [Endless mode (dodge the pellets)](#endless-mode-dodge-the-pellets)
- **Lock** — makes Flowey click-through so you can't hit him by accident while gaming or watching videos; lock/unlock from the right-click menu or the tray
- **Stays above windowed games** when always-on-top is on
- **Size tiers** — 200 / 150 / 125 / 100 / 75 / 50 / 25% (whole-number steps), pet and dialogue bubble scale together; resizing keeps Flowey on screen
- **Flirt system** — a dedicated interaction with hidden easter eggs
- **Hundreds of lines** — all in `dialogue*.json`, editable without touching code
- **Pomodoro timer** with an on-pet countdown
- **Reminders that follow up** if you dismiss them without responding
- **Stats panel** — days together, clicks, interactions, easter-egg progress, battle best times
- **Game easter eggs** — reacts when UNDERTALE / DELTARUNE starts (process name only)
- **Chat** (from 3.4.0) — right-click → ACT → 聊天, type and press Enter to talk to Flowey; he answers one sentence per bubble, one expression per sentence. Needs your own API key, see [What's new in 3.4.0](#whats-new-in-340)
- **One-click update** — Flowey tells you when a new version is out, and the tray gets an "Update to vX" entry that downloads, verifies, replaces and restarts for you (from 3.3.0 on; see [Upgrading to 3.3.0 and one-click update](#upgrading-to-330-and-one-click-update))
- **Data survives upgrades** — from 3.2.0 on, settings and stats live in a fixed folder

### Screenshots (3.6.0)

<p align="center">
  Right-click menu<br>
  <img src="docs/screenshots/menu.jpg" alt="Right-click menu" width="420">
</p>

<p align="center">
  Choosing level mode<br>
  <img src="docs/screenshots/level-mode-menu.jpg" alt="Choosing level mode" width="420">
</p>

<p align="center">
  Flowey talks<br>
  <img src="docs/screenshots/flowey-talks.png" alt="Flowey talks" width="420">
</p>

<p align="center">
  Dodging bullets<br>
  <img src="docs/screenshots/rain.png" alt="Dodging bullets" width="420">
</p>

<p align="center">
  Attack bar<br>
  <img src="docs/screenshots/attack-bar.jpg" alt="Attack bar" width="420">
</p>

<p align="center">
  GAME OVER<br>
  <img src="docs/screenshots/game-over.png" alt="GAME OVER" width="420">
</p>


### Level mode

New in 3.6.0. Unlike the endless mode below, this is a story-driven, turn-based fight: one tutorial plus 3 levels.

- **How to open it** — right-click Flowey → 战斗 (FIGHT) → 关卡模式 (level mode). The window opens where Flowey is; the real Flowey hides and the Flowey you see is the one inside the window. When you close the window he comes back to where he was. 无限模式 (endless mode) is the original dodging game, see the next section.
- **Tutorial** — the first time, you start in the tutorial where Flowey teaches you to "touch the friendliness pellet". There are no buttons to press and deaths are not counted. Level 1 unlocks once the tutorial is done.
- **Timeline** — after the tutorial, opening level mode always starts at the timeline: one row per level, the next level unlocks when you clear the previous one, cleared levels are marked with ★ and a count. Pick with Up/Down or W / S, then Space or click. Replaying a cleared level is also done here.
- **A turn** — each turn you pick FIGHT / ACT / ITEM / MERCY, then dodge pellets in a small box. FIGHT needs a well-timed attack bar; ACT lets you check, threaten or flirt; ITEM lets you eat something to heal; MERCY only works once Flowey has softened. Flowey goes through three phases, with different lines and patterns each time — how to win is for you to find out.
- **The heart** — controlled with the mouse or WASD / arrow keys. HP differs per level (20 in level 1, 30 in levels 2 and 3). Pellet colours are the same as in endless mode (white / blue / orange / green); Flowey explains a colour the first time it shows up.
- **Saving** — progress (tutorial done or not, how far you have unlocked, clear counts, death counts, …) is stored in `stats.json` under `level_progress` and survives restarts. After dying you can hit "try again"; closing the window is fine too — next time you come back to the timeline.
- **Drag the edges or corners to enlarge the window** — the level window is one black window; move the mouse to an edge or corner and drag to scale it proportionally, handy on big screens.
- **How it differs from endless mode** — endless mode is about dodging for as long as you can, with three difficulties and a best-time record; level mode has a story and lines, an HP bar, turns and a saved progress, but no leaderboard. Some patterns are shared, but the level box is smaller and the patterns are re-laid out for it; the numbers of the two modes do not affect each other.

### Endless mode (dodge the pellets)

Right-click Flowey → 战斗 (FIGHT) → 无限模式 (endless mode) to play a small dodging game against him: keep dodging for as long as you can (endless mode).

- **Starting** — the battle window appears next to Flowey, and the pellets come from his direction. First pick a difficulty: `* 一级` (level 1), `* 二级` (level 2) or `* 三级` (level 3) with Up/Down or W/S, or click one; press Space, or click one of the rows, to start. Flowey remembers the level you picked last time. To leave, press Esc or click the × in the top-right corner.
- **Playing** — use the mouse (the red heart chases the cursor at a limited speed, it doesn't teleport) or WASD / the arrow keys. You have 20 HP; a hit costs HP and gives you 1 second of invincibility. When the heart turns blue it falls under gravity: jump with Space / Up / a click. Press P or Esc to pause; the game also pauses by itself whenever the window loses focus (for example when you click another window) — click the window or press Space / P to continue.
- **Pellet colours**
  - **White** — hurts when touched.
  - **Blue** — safe if you stand still; it only hurts if you are moving when it touches you.
  - **Orange** — safe only if you keep moving; it hurts if you are standing still when it touches you.
  - **Green** — heals. The kind that slowly drops from the top heals 2 HP; the kind that drifts in from the side with a few white guards heals 3 HP.
- **It gets harder** — the longer you last, the more patterns appear (17 in total) and the faster the pellets fly. There are short breathers now and then, and green pellets show up when you are hurt.
- **Records** — your longest survival time is saved separately for each difficulty and shown under right-click → ITEM (物品) → 记录; it is still there after you quit and restart Flowey.
- **Sound** — the battle sound effects (hit, heal, heart turns blue, heart breaks) and the game-over music follow SAVE (存档点) → 静音 (mute) and 音量 (volume); turning mute on stops music that is playing right away. The small "blip / click" sounds in the battle menu follow the 界面音效 (UI sounds) switch.
- **Flowey during a battle** — he is busy watching you dodge: he ignores clicks, dragging and right-clicks, and stops his random chatter. He does talk during the battle (start, getting hit, surviving 1 / 5 / 10 minutes, being defeated, a new record); the lines are in `dialogues_battle.json`, which you can edit. The battle window closes by itself when you hide, lock or quit Flowey.

### What's new in 3.6.1

- **Fixed** — on New Year's Day and Christmas Day, every click on Flowey got the holiday line. He now says it once a day, and restarting does not make him repeat it
- **Fixed** — the 0:00 and 3:33 easter-egg lines were repeated on every click within that minute. He now says each of them once a day

### What's new in 3.6.0

- **New "关卡模式" (level mode)** — right-click → 战斗 → 关卡模式. A tutorial plus 3 levels, a full turn-based battle (FIGHT / ACT / ITEM / MERCY), Flowey's three phases of lines and patterns, a timeline level select and a saved progress. See [Level mode](#level-mode)
- **The old "战斗" is now called "无限模式" (endless mode)** — gameplay, numbers and records are unchanged; it now sits next to level mode in the 战斗 submenu
- **The level window can be enlarged by dragging its edges or corners** — proportional scaling
- **Voices in level mode** — Flowey's speech and the narration text type with sound

### What's new in 3.5.0

- **New "战斗" (Battle) — an endless dodging mode** — 17 patterns, two kinds of healing pellets (the one that drops from the top heals 2, the one with guards heals 3), three difficulty levels (level 1 / 2 / 3), a best-time record, battle sound effects and game-over music, and lines Flowey says during the battle. See [Battle (dodge the pellets)](#endless-mode-dodge-the-pellets)
- **The stats panel now shows battle records** — one row per difficulty
- **Privacy notes updated** — [Network & privacy](#network--privacy) now spells out how API chat works

### What's new in 3.4.1

- **Fixed** — the first sentence of a chat reply was sometimes cut off and replaced by the next one before it finished typing
- **Improved** — after each sentence of a chat reply, he now pauses for a while, scaled to how long that sentence is, before moving on to the next. To make it faster or slower, edit `read_pause_base_ms`, `read_pause_per_char_ms`, `read_pause_min_ms` and `read_pause_max_ms` under `api_chat` in config.json (in milliseconds; quit Flowey from the tray before editing)

### What's new in 3.4.0

- **Flowey can chat now** — right-click → ACT (行动) → 聊天 opens an input box; type and press Enter to send, Esc or the × to close it. He replies one sentence per bubble with one expression each, and remembers the last 6 rounds of the conversation (in memory only — he forgets when you quit)
- **New "API 设置" entry under SAVE (存档点)** — chat needs your own API key. DeepSeek is the default; you can also enter the address (must start with `https://`) and model name of any other OpenAI-compatible provider. When you save, Flowey tests the connection once and tells you whether it worked; with no key configured he only tells you to go set up the API
- **Getting a DeepSeek key** — sign up at the [DeepSeek platform](https://platform.deepseek.com/api_keys), top up, create a key and paste it into the "API 设置" panel. Chat costs are charged to your own account and have nothing to do with the author
- **Anti-spam** — at least 3 seconds between two messages, at most 80 messages per 10 minutes
- **Fixed** — a wrong expression name used to leave Flowey without a face; it now falls back to the default expression

### What's new in 3.3.0

- **One-click update** — click "Update to vX" in the tray: the package is downloaded in the background, verified, the program files are replaced and the new version starts. Any failure leaves a working version behind (a failed download / verification / unpack opens the download page; a failure while replacing files rolls back to the old version automatically)
- **7 size tiers in whole-number steps** — 200 / 150 / 125 / 100 / 75 / 50 / 25%; old settings snap to the nearest tier, and Flowey is kept on screen after a resize
- **No longer follows Windows' fractional display scaling** (125%, 150% ...) — fixes the pixel font being cut off at those scales, including the text in the stats panel
- **New flirt lines** — tiers are now 1 / 2-25 / 26-70 / 71+, and the top tier shows your real flirt count. **The flirt counter is reset once in 3.3.0**
- **New update-related lines** — downloading, updating, done, failed
- **Fixed the anti-cheat wrongly flagging "tampering"** — after long normal use the click count could be mistaken for an edited save and reset; the backup now follows every click, and existing users are aligned once on upgrade

### Screenshots

See the [中文](#截图) section above.

### System requirements

- Windows 10 / 11, 64-bit
- The packaged build needs no Python or runtime install
- Python 3.9+ only if you run from source

### Download

1. Get the latest zip from the [Releases page](../../releases/latest).
2. Extract it anywhere.
3. Run `FloweyPet.exe`.

### Upgrading from 3.1.1 or earlier

Older versions kept `config.json` and `stats.json` next to the exe; 3.2.0 moves them to a fixed folder and migrates them automatically on first launch, as long as it can find them:

- **Extract over the old folder** (quit the old Flowey from the tray first). Done.
- **Extract to a new folder.** If the old version had autostart on, the new one follows that entry and finds the old folder by itself. Otherwise, copy `config.json` and `stats.json` from the old folder next to the new `FloweyPet.exe` and start Flowey again. If you already launched the new version once, quit it, drop the files in, and relaunch; anything recorded in between is backed up first.

Old files are only copied, never moved or changed. After this one upgrade, future versions need no manual steps. The old `C:\FloweyPet\` log folder can be deleted.

### Upgrading to 3.3.0 and one-click update

- **3.2.0 → 3.3.0 needs one manual download**: 3.2.0 has no one-click update yet. Get the new zip from the [Releases page](../../releases/latest), quit Flowey, then extract over the old folder (or into a new one). Your settings and stats live in `%APPDATA%\FloweyPet` and are kept.
- **From 3.3.0 on**: when the tray shows "Update to vX", click it. Flowey downloads the package in the background, checks it against the SHA256 and size in `version.json`, and only then quits, replaces the program files and starts the new version.
- **If something fails**: a failed download, verification or unpack leaves the current version untouched and opens the download page for a manual update; an error or interruption (e.g. power loss) while replacing files is rolled back to the old version automatically.
- **Install location**: don't put Flowey in a folder that needs administrator rights, such as `Program Files` — it can't replace itself there, and "Update to vX" will only open the download page. The desktop, Documents or any folder you created is fine.

### Antivirus false positives

The exe is built with PyInstaller and is not code-signed, so a few antivirus products may flag it. All code is public in this repository; you can also run from source.

### Network & privacy

- There are three kinds of network access:
  - **Update check** — periodically reads one public `version.json` file from this repository. Nothing is sent besides the app version in the request header.
  - **One-click update** — only happens after you click "Update to vX" in the tray. Flowey downloads the update package from this repository's GitHub Releases, checks its integrity against the SHA256 and size in `version.json`, and only then replaces the program files. If you don't click, nothing is downloaded or replaced.
  - **API chat** (from 3.4.0) — only after you have configured a key, and only when you send Flowey a message or press save in the "API 设置" panel. What is sent: what you typed, Flowey's persona text (`persona.md`), the last few rounds of the conversation, the current time, how many days you have been together, plus a few reply-format instructions added by the program. It goes straight to the provider address you entered (DeepSeek by default), never through any server of the author's, and only over https. **If you don't use chat, nothing is sent.**
- What the provider charges you and how it handles what you send are governed by that provider's pricing and privacy policy (for example DeepSeek's). The author receives no data at all.
- Apart from these three, nothing is uploaded; what API chat sends goes only to the provider you chose.
- Your API key is stored in `%APPDATA%\FloweyPet\api_key.txt` as plain text, not in `config.json`. Don't send that file to anyone. To remove it, click "删除钥匙" (delete key) in SAVE → API 设置.
- Chat contents are not saved to any file; Flowey forgets them when you quit. Logs contain neither chat contents nor the key.
- An update leaves `.update_backup` (a backup of the previous version) and `.install_manifest.json` (the list of installed files) in the install folder. Your settings and stats live in `%APPDATA%\FloweyPet`, which updates never touch.
- Turn the update check off under right-click menu → SAVE (存档点) → 检查更新, and don't configure an API key, to stay fully offline.
- Game easter eggs read running **process names** locally — never window titles, window contents or screenshots.
- Separately, a few hidden easter eggs scan the titles of visible windows once, only to see whether another desktop-pet program is running (looking for keywords such as 桌宠 or "shimeji"). The comparison happens locally; nothing is stored or sent.

### Where data lives

| What | Where |
|---|---|
| Settings, stats | `%APPDATA%\FloweyPet\` (`config.json`, `stats.json`) |
| API key | `%APPDATA%\FloweyPet\api_key.txt` (plain text; don't share it) |
| Logs | `%APPDATA%\FloweyPet\logs\` (update progress goes to `update.log`) |
| Update backup and install list | `.update_backup\` and `.install_manifest.json` in the install folder |
| Autostart | `FloweyPet` under `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` |
| Anti-cheat click-count backup | `HKCU\Software\FloweyPet` |

To reset everything, quit Flowey and delete `%APPDATA%\FloweyPet`.

### Run from source

```powershell
pip install -r requirements.txt
python main.py
```

Source runs keep their data in `dev_data/` inside the repo (git-ignored), separate from the packaged build.

Run the tests:

```powershell
python tools/run_tests_isolated.py
```

### Build

```powershell
python -m PyInstaller FloweyPet.spec --noconfirm
```

Output goes to `dist\FloweyPet\`. The dialogue JSON files are listed in the spec and land next to the exe automatically.

### Credits & disclaimer

- *Undertale* and Flowey are created by Toby Fox. This is an unofficial fan work, not affiliated with or endorsed by Toby Fox.
- Character art, the battle screen's images and sounds (including the game-over music) and some other sound effects are adapted from *Undertale* for this fan project; all rights remain with the original creator.
- The assets used by level mode (3.6.0) also come from *Undertale*; all rights belong to Toby Fox, and this project is non-commercial: the white speech bubble, the GAME OVER lettering, Flowey's talking sounds (`snd_floweytalk1` / `snd_floweytalk2`) and the typing sound of the narration text (`snd_txt2`).
- The "spaghetti" in the levels is a nod (a meme) to Papyrus, not an original asset.
- Menu sound effects come from a free *Undertale* fan-made asset pack — thanks to all the fan creators who make things for *Undertale* out of love.Thanks to Bilibili user Shilao Zimiao for providing the select audio and save file audio.
- Fonts:
  - [Fusion Pixel](https://github.com/TakWolf/fusion-pixel-font) by TakWolf, SIL Open Font License 1.1 (`assets/fonts/FUSION-PIXEL-LICENSE.txt`)
  - [DSEG7](https://github.com/keshikan/DSEG) by keshikan, SIL Open Font License 1.1 (`assets/font/DSEG-LICENSE.txt`)
- The **code** is released under the MIT License (see [LICENSE](LICENSE)). This grants no rights to *Undertale*'s characters, art or sounds — please don't use them commercially.
