# GPT桌宠 · 连贯陪伴版 4.5.0

一只淡紫色的桌面陪伴精灵。点击她就能聊天，名字由你决定。启动以虚线构筑标记，再平滑汇聚成人形并缩回桌面位置，日常按时间学习、侧躺、听歌、休息，陪你慢慢过一天。

## 使用

4.5.0 连贯陪伴：睡醒先保持侧躺睁眼，学习和听歌结束后轻轻舒展，再回到日常。主动问候、作息与活动提示共用每天最多4次、间隔45分钟的预算，聊天后安静10分钟，游戏与专注期间暂缓。用户设置的待办提醒独立计时。

记忆管理支持查看、编辑、删除及暂停。明确称呼立即记住；生活喜好在两轮交流中重复提到后记作偏好，第一次观察作为候选留在本机；学习与研究方向保留30天，手动“记住：”长期保留。聊天、记忆与候选均保存在固定数据目录并由Windows用户加密。模型继续仅输出文字。


4.4为统一版，合并了试用版的“今日管家”、本地待办与提醒、按时钟切换的作息，以及低频小云彩蛋。保留正式版的虚线构筑开场、独立眨眼、小动作、置顶和鼠标穿透。

右键托盘进入“今日管家”，也可在聊天中输入“查看待办”。支持“待办：整理数据”“20分钟后提醒我喝水”“明天09:30提醒我开会”。待办和提醒加密保存在程序旁的数据目录，内容在本机处理，不进入云聊天历史。提醒需要程序运行，专注、安静或游戏期间推迟。

4.4.0增加独立保存的鼠标穿透。托盘右键菜单的“鼠标穿透”可随时开关；开启后点击落到下面的窗口，可从托盘继续打开聊天和设置。它与游戏模式分别管理，保留日常小动作。开机启动会恢复上次选择。

4.2增加安静的小动作：独立眼部眨眼、短暂好奇观察、轻摆尾巴、抱云、阅读时轻微调整，以及聊天时的倾听和回应。默认眨眼随机间隔20—45秒；较明显的小动作每隔约3—5分钟出现一次，前后留有静止。专注与游戏期间仅保留较慢眨眼；睡眠、临时安静期间暂停这些动作。系统长时间休眠后重新安排节奏。

![低频小动作示例](小动作预览.png)

“外观”页可调整好奇与舒展间隔，或关闭小动作。鼠标靠近时只短暂看一眼；小云独立出现安排在更长的间隔。开场、记忆和聊天保留原有行为。

![虚线标记汇聚开场](预览.gif)

4.1开场约7.8秒：虚线按顺序点亮标记，标记与759个粒子的连续成形重叠衔接，澜澜完整显现，最后以缓入缓出的曲线缩回桌面位置。开场期间点击托盘“找她”可直接进入聊天。日常动作和问候在开场结束后接续。

从 [Releases](https://github.com/Aura-fen/lanlan-desktop-pet/releases/latest) 下载 `GPT-zhuochong-share.zip`，解压后双击 `GPT桌宠.exe`。

右键打开“管家设置”：日常页修改名字、作息和开机启动；连接页填写自己的 **DeepSeek API 密钥**，模型可选 `deepseek-flash` 或 `deepseek-v4-pro`。首次使用默认关闭开机启动，按自己的习惯开启。

点击角色展开聊天，Enter发送，Shift+Enter换行。“••• → 我们的小记忆”可以查看偏好、添加或删除一条记忆、查看最近聊天、暂停保存、全部清空。“重新聊起”新开一段聊天，已记住的偏好继续保留。

她会从你直接说的“我喜欢……”“叫我……”“我在研究……”中记住小事，也可以发“记住：我喜欢安静的钢琴曲”。已保存的偏好会随聊天提供给API，让交流逐渐熟悉。保留最近20段聊天，每段最近20条；重启后恢复最近一段。清空同时取消当前回复。

玩游戏、听音乐时偶尔搭句话，用电脑久了轻声提醒休息。活动提示共享15分钟间隔，专注或安静期间暂停。可直接说“安静半小时”“陪我专注25分钟”“看看电脑状态”“回到右下角”。

## 数据和权限

API密钥、记忆用当前Windows账户的DPAPI加密，保存于 `程序所在文件夹\数据`。发行包为空白配置，每位使用者填写自己的密钥。聊天时，当前对话、已保存偏好与概括的游戏/音乐状态通过HTTPS发给DeepSeek；日常提醒在本机运行。

模型只返回文字，工具执行接口已移除。文件读写、目录浏览、程序启动、终端命令均未向模型开放；记忆与设置由固定的本机代码管理。检查记录及剩余风险见 [SECURITY.md](SECURITY.md)。

## 源码运行与打包

从4.0升级时先退出旧版，将 `%LOCALAPPDATA%\GPTCompanionPet` 内的 `settings.json`、`deepseek-settings.json`、`deepseek.dpapi`、`companion-memory.dpapi` 移至EXE旁的“数据”子目录，再启动新版。后续只使用这个目录。分享时只发送发布ZIP，个人“数据”目录留在自己电脑。

Windows 10/11，Python 3.14：

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe desktop_pet.py
```

```powershell
.\.venv\Scripts\python.exe check_memory_security.py
.\.venv\Scripts\python.exe check_companion.py
.\.venv\Scripts\python.exe -m pip install pyinstaller==6.22.3
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm desktop_pet.spec
```

主程序：`lanlan_desktop.py`；聊天：`pet_chat.py`；加密记忆：`companion_memory.py`；界面：`friend_ui.py`、`preferences_ui.py`。素材位于 `assets/`，延续原项目角色。

开场在 `construction_intro.py` 中独立绘制，飞行路径、龙形变换和飞行素材已从源码与打包清单移除。动效参考 [Codrops粒子形状过渡](https://tympanus.net/codrops/2013/07/03/interactive-particles-slideshow/) 的形状对应思路，绘制实现与角色素材沿用本项目。

小动作在 `micro_actions.py` 独立排程与绘制，参考 [Spine官方关于叠加动画层的讨论](https://en.esotericsoftware.com/forum/d/26314-mixing-track--animations) 以及 [Bloop关于次要动作和节奏的说明](https://www.bloopanimation.com/the-12-principles-of-animation/)，将眨眼与身体动作分开。未增加联网、桌面读取或文件操作能力。
