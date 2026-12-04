# GPT卓宠 

Windows 桌面宠物。启动后，虚线逐步绘出赛博徽记，徽记散成光点并汇聚成 Q 版角色，最后缩至桌面右下角。日常动作包括挥手、散步、睡觉、工作、听音乐、摸鱼、伸懒腰，以及近距离观察鼠标。退出时会挥手告别。

![开场预览](预览.gif)

## 直接运行

下载最新 Release 中的分享压缩包，解压后双击 `GPT卓宠.exe`。首次启动会播放约 6 秒的开场动画。点击任务栏通知区域的图标，或右键桌宠，可打开动作菜单。

在菜单中选择 **修改名字…**，输入喜欢的名字。名字、位置、大小和行为选项保存在当前用户的 `%LOCALAPPDATA%\IconGatherDesktopPet\settings.json`。也可以从命令行传入名字：

```powershell
.\GPT卓宠.exe --name "我的桌面精灵"
```

想在登录 Windows 桌面后自动播放开场，可按 `Win + R`，输入 `shell:startup`，在打开的文件夹中添加 EXE 的快捷方式。

## 从源码运行

需要 Python 3.11 以上和 Windows 10/11。

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe desktop_pet.py
```

打包 EXE：

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\.venv\Scripts\pyinstaller.exe --noconfirm --clean desktop_pet.spec
```

输出位于 `dist`。`make_preview.py` 用同一套 Qt 动画渲染无声 MP4 和 GIF，运行它还需安装 `pillow numpy imageio imageio-ffmpeg`。

## 发布素材

- `演示视频_无声.mp4`：16:9，无配音，可用于视频平台展示。
- `预览.gif`：适合 GitHub README。
- `assets/`：徽记、人形和待机动作素材。

开场动画由 `intro.py` 控制，日常动作与菜单由 `desktop_pet.py` 控制。此版本使用独立配置目录，可以和龙形飞行版分别运行。

