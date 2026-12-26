<div align="center">
  <img src="assets/brand/logo.svg" width="96" alt="物志" />
  <h1>Thingory Film</h1>
  <p>物志 Android 宣传片的录制、剪辑、合成与混音工程</p>
</div>

这支 90 秒短片从一张订单截图开始，演示 AI 识别、分件入库、手动记物、筛选、订阅和支出统计。工程用 ADB 和 scrcpy 录制实际操作，按原始时间戳解码画面，用 Skia 叠加手机边框、触点和中文标题，最后通过 FFmpeg 输出 4K 60 fps 视频。[物志主项目](https://github.com/dingyi222666/thingory)

公开仓库包含制作脚本、示例账本、订单模板、字体、标志和素材来源清单。完整渲染需要自备录屏和音频。商品图、原始订单截图、成片和本地工作目录均由 Git 忽略。

## 快速验证

在仓库根目录运行以下命令。需要 uv 和中文字体，支持苹方简体或 Noto Sans CJK SC。片尾仅使用仓库内的品牌资源和系统字体。

```sh
uv venv --python 3.12 work/venv
uv pip install --python work/venv/bin/python -r requirements.txt
work/venv/bin/python studio/render.py proof 88 --width 1920
```

打开 `work/proof-88.00.png` 检查字体和标志。完整视频导出还需要 ffprobe 和启用了 libx264、AAC 的 FFmpeg。

## 准备本地素材

| 路径 | 内容 |
| --- | --- |
| `assets/takes/` | 14 段竖屏录制，文件名见下方。支持 1200 × 2670 和 920 × 2048。 |
| `assets/music/Scaling-Up.flac` | 原片使用 Ruskerdax 的《Scaling Up》。原始文件地址与校验值见[配乐说明](credits/Ruskerdax-Scaling-Up.txt)。 |
| `assets/sfx/` | 14 个界面、按键和滑动音效，按[来源清单](credits/sfx.json)中 files 的键命名。 |
| `assets/items/` | 补录时可选的商品封面，文件名为[商品清单](credits/products.json)中的键加 `.png`。 |

原片的录屏顺序如下。换用自己的录屏时，请在 [studio/cut.py](studio/cut.py) 更新 `SHOTS` 中的时间对，每对依次表示成片秒数和录屏秒数。触点坐标采用 1200 × 2670 的逻辑画面。

```text
order.mp4           recorded-items.mp4
wall.mp4            open.mp4            name.mp4          price.mp4
save.mp4            brand.mp4           detail.mp4        plan.mp4
summary.mp4         stats.mp4           theme.mp4         palette.mp4
```

[studio/titles.py](studio/titles.py) 控制字幕、图标、配色和片尾。[studio/sound.py](studio/sound.py) 剪辑现成配乐，并用时间线中的触点同步音效。更换曲目时，按新录音修改节拍、剪辑点和署名。

## 渲染与导出

```sh
work/venv/bin/python studio/sound.py
work/venv/bin/python studio/render.py preview
work/venv/bin/python studio/render.py movie
work/venv/bin/python studio/render.py share
```

- `preview` 生成 `work/draft.mp4`，支持先放入录屏并跳过混音，预览无声画面。
- `movie` 输出 3840 × 2160 的 `Thingory.mp4`。`share` 从它生成 `Thingory-1080p.mp4`，复用 AAC 音轨。两版均为 60 fps，导出时自动检查帧数、时长、色彩标记和完整解码。

## 补录 Android 操作

拍摄工具使用独立包 `com.thingory.app.film`。先准备 JDK、Android SDK、rsync、ADB、scrcpy 及物志客户端源码。构建脚本会将客户端复制到 `work/client/`，所有拍摄专用改动都发生在副本中。[原片对应的客户端版本](https://github.com/dingyi222666/thingory/tree/a37f482b76d550f521b758f6e625e7826b91ac84/client)

```sh
work/venv/bin/python capture/build.py --client ../thingory/client
adb install -r work/film.apk
work/venv/bin/python capture/seed.py
```

将 `--client` 指向你的物志客户端目录。把本仓库放在物志主目录内时，默认路径 `../client` 即可。Gradle 依赖已缓存时可以加 `--offline`。导入示例账本后，在 1200 × 2670 的设备上打开拍摄版家当墙，按下例录制。结束时恢复系统演示模式。

```sh
work/venv/bin/python capture/demo.py start
work/venv/bin/python capture/take.py wall
work/venv/bin/python capture/demo.py restore
```

录屏先写入 `work/wall.mp4`。按[操作脚本](capture/takes.json)逐段录制并检查起始页面，再将选定的镜头放入 `assets/takes/`。

AI 段落单独录制。给[订单模板](capture/order.html)准备 `mouse.png` 和 `keyboard.png` 两张商品图，截取示例订单后在拍摄版中选择「AI 识图」。原片通过本地模型桥接调用 DeepSeek，压缩了等待时间，并排展示同次入库的两个详情页。在线重录需自行配置模型服务。

## 许可与署名

工程代码采用 [GNU AGPL-3.0-only](LICENSE)，与物志主项目一致。字体、图标和第三方素材分别适用各自的许可。[素材来源与版权](CREDITS.md) · [原片发布署名](发布署名.txt)
