# PlayerK

PlayerK 是一款 Windows 桌面音频播放器。它可以播放本地文件，也能搜索公开视频并只播放声音。想跟唱时，接上耳机，打开同步歌词和麦克风耳返即可。

## 从源码启动

推荐 **Windows 10 / 11 x64** 和 **Python 3.12 x64**，安装 Python 时保留 Tcl/Tk 和 Python Launcher。将仓库克隆或解压到可写目录，在项目根目录打开 PowerShell。

```powershell
py -3.12 -m pip install --target .deps -r requirements.txt
py -3.12 -X utf8 player.py
```

请保留 `--target .deps`。播放器从该目录加载 ffpyplayer 提供的 FFmpeg 和 SDL2 文件，单独全局安装依赖无法满足这个路径要求。部分网站解析还需要 Node.js 或 Deno。

### 可选的无控制台启动器

源码仓库不附带预编译的 EXE。安装依赖后，可在同一目录运行以下命令。

```powershell
.\build-launcher.ps1
.\PlayerK.exe
```

构建脚本使用 Windows 自带的 .NET Framework C# 编译器。启动器依次查找 `PLAYERK_PYTHONW` 环境变量指定的路径、项目下的 `.venv\Scripts\pythonw.exe` 和 PATH 中的 `pythonw.exe`。如果没有配置 PATH，可以直接用上面的源码启动命令。启动器需要与源文件及依赖目录放在一起。

## 播放和管理曲目

| 操作 | 使用方法 |
| --- | --- |
| 本地播放 | 按 Ctrl+O 多选 MP3、FLAC、WAV、M4A 等文件，自动播放第一首 |
| 在线搜索 | 按 Ctrl+F，选择哔哩哔哩、YouTube 或 SoundCloud，输入关键词并按回车，双击结果播放 |
| 网址播放 | 在搜索框粘贴公开的单个视频网址，按回车 |
| 加入播放列表 | 在左侧按 Ctrl 或 Shift 多选，点击右侧的「加入左侧选中项」 |
| 切换顺序 | 支持顺序播放、列表循环、单曲循环、随机播放和置顶。播放列表在退出后清空 |
| 调整进度 | 单击或拖动底部进度条，直播等流媒体可能不支持跳转 |

优先请求独立音轨。只有音视频合并流时，仍会传输视频数据。平台登录要求、区域限制、接口变化和网络状态都会影响可用性。默认直连，使用系统代理时可取消「直连网站」。

B 站搜索失败时，可以点击「网页搜索」，在浏览器中选中结果页正文并复制，回到 PlayerK 点击「导入 B 站」。如果浏览器只复制了纯文本，请改用单个视频链接。

## 歌词与字幕

- 在本地音频旁放置同名字幕，如 `讲座.wav` 和 `讲座.srt`。也可以点「本地歌词」，查看项目下的 `LRC`、`SRT`、`VTT` 目录或浏览其他位置。
- 歌词区支持 1、3、5、7 行。当前句以红色显示，暂停和跳转时同步更新。
- 搜索时自动保存首个有可用时间轴的歌词版本，并按来源格式归档。不同录音版本可能存在时间差，可按歌手、专辑、时长核对并双击切换。
- 在歌词窗口用 Ctrl 或 Shift 多选，可以批量导出简体 LRC 或 SRT。没有时间轴的纯文本会跳过。播放器不提供语音转写。

## 麦克风耳返

先戴好耳机，选择麦克风和返听输出，再点击「开启耳返」。建议从较低音量开始。两条电平分别表示麦克风输入和处理后的返听信号。可以独立调整伴奏、人声、混响和自动增益。按 Ctrl+M 收起或展开调音区。

收起调音区不会关闭麦克风。点击「关闭耳返」、暂停、停止、切歌或退出会结束监听。实际延迟取决于声卡、耳机和驱动。此功能不消除音源中的原唱。

## 数据与隐私

- 打开本地音频不会自动把文件名上传到歌词服务。耳返在本机处理，不保存或上传麦克风录音。
- 使用主搜索框搜索关键词时，关键词会同时发往所选平台和 [NotchMuse](https://notchmuse.com/zh/lyrics-downloader/)。播放网址需要访问相应网站及其媒体服务器。
- 只有点击「导入 B 站」才读取剪贴板中的 HTML，用于在本地提取标题及视频链接。应用不导入浏览器登录凭据。
- 自动保存的歌词、音频、依赖、可执行文件和本地截图不随源码发布。请仅使用有权访问和保存的内容。

## 开发与测试

在 Windows 桌面环境中运行以下离线测试。播放测试使用模拟音频设备和本机 HTTP 服务。

```powershell
foreach ($test in 'test_titles.py','test_captions.py','test_lyrics.py','test_playlist.py','test_karaoke.py','test_local.py','test_windowbar.py') {
    py -3.12 -X utf8 $test
    if ($LASTEXITCODE) { throw "$test failed" }
}
```

`test_search.py` 和 `test_bili.py` 会连接外部网站，请按需单独运行。网站接口变化时，可运行 `py -3.12 -m pip install --upgrade --target .deps -r requirements.txt` 更新依赖。

## 许可与致谢

PlayerK 自有源码采用 [MIT License](LICENSE)。第三方依赖、媒体和歌词各自适用其原有许可或授权条件。

媒体解析使用 [yt-dlp](https://github.com/yt-dlp/yt-dlp)，解码和音频设备支持使用 [ffpyplayer](https://github.com/matham/ffpyplayer) 提供的 [FFmpeg](https://ffmpeg.org/) 与 [SDL](https://www.libsdl.org/)。功能与界面设计参考了 [minitone](https://github.com/ldgnu/minitone)、[mpv-youtube-search](https://github.com/rozari0/mpv-youtube-search)、[YesPlayMusic](https://github.com/qier222/YesPlayMusic) 和 [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets)。
