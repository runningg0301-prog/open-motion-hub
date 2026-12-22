# Open Motion Hub · 三维人物动作库

用中文找人物动作，在浏览器里逐帧预览，按编号导入 Blender。适合查找表演参考、制作动画预演和挑选重定向素材。

**11,273 项索引**，含 11,261 条动态轨迹和 12 个静态姿势。双人同场的两位演员按两条轨迹计。不同演员和不同录次保留独立编号。

[下载浏览器与索引](https://github.com/runningg0301-prog/open-motion-hub/archive/refs/heads/main.zip)　·　[按来源下载动作包](docs/downloads.md)　·　[完整索引 CSV](动作索引.csv)　·　[署名和许可](#来源与使用)

## 把仓库链接发给 AI

复制下面一句话给能访问网络并运行本机程序的 AI。把“拾取箱子”换成想要的动作即可。

> https://github.com/runningg0301-prog/open-motion-hub 请使用仓库里的 Motion Hub Skill，找一个拾取箱子的全身动作，下载并导入新的 Blender 工程，验证后把文件给我。

如果前文已经说明动作，只发仓库链接也可以。没有描述时，AI 需要先问你想找什么动作。只有聊天权限的 AI 无法直接操作你的 Blender。导入会创建独立骨架，绑定到已有角色还需重定向。

**For AI agents** · Read the [Motion Hub Skill](skills/motion-hub/SKILL.md) ([raw instructions](https://raw.githubusercontent.com/runningg0301-prog/open-motion-hub/main/skills/motion-hub/SKILL.md)). Use the [small standalone ZIP](https://github.com/runningg0301-prog/open-motion-hub/releases/download/motion-hub-skill-v1.0.0/motion-hub.zip) or the bundled `skills/motion-hub` folder. Search by the user's action, fetch only the selected files, and verify the Blender output when requested.

### 直接运行或安装 Skill

[下载 Motion Hub Skill](https://github.com/runningg0301-prog/open-motion-hub/releases/download/motion-hub-skill-v1.0.0/motion-hub.zip) 含 11,273 项离线索引。解压后可把完整的 `motion-hub` 文件夹放到支持 SKILL.md 的客户端技能目录，也可以在文件夹内直接运行下面的命令。需要 Python 3.10+ 和 curl，导入时还需本机 Blender。Windows 可以把 `python3` 换成 `py -3`。

```sh
python3 scripts/motion.py search "拾取箱子"
python3 scripts/motion.py import A-599b93708b --out pickup.blend
python3 scripts/motion.py import HH01_001 --pair --out handoff.blend
```

仓库根目录下的脚本路径为 `skills/motion-hub/scripts/motion.py`。支持 `fetch` 仅下载、`--project` 读取已有工程、`--out` 另存新文件。默认在后台生成并重开验证，不覆盖原文件。直接导入已打开的场景需要 AI 具备本机 Blender 控制权限。动作文件和署名清单默认保存在当前目录的 `motion-hub-files` 下。

![在浏览器中预览搬箱上架，使用 HOLD 的人体骨架和箱子轨迹](docs/preview.jpg)

## 第一次使用

1. 下载并解压上方的浏览器与索引，保留整个目录。双击 **动作库.html**，建议使用新版 Chrome。可直接播放 152 项 GLB 内容及 62 条 BCU 骨架预览。
2. 在搜索框里输入“搬箱上架”“儿童 助跑跳跃”或“玻璃吹制”。多个关键词用空格分开。按空格播放或暂停，左右箭头逐帧查看，拖动旋转视角。
3. 标为 **ZIP** 的条目可以点击“下载动作包”，再点“打开已下载的 ZIP”。选择刚下载的原包即可预览，同一包的其他动作也会一起解锁。文件只在本机读取。重新打开页面时需要重新选择 ZIP。
4. 要长期离线使用，运行下方安装命令后刷新页面。标为“在线”的 CMU 动作按需从上游获取。BCU 的原始 FBX 需下载对应的 ZIP。

| 想找的动作 | 搜索词或编号 | 内容 |
| --- | --- | --- |
| 走路 | `Q046` | 标准人形，可直接预览 |
| 伸手拿东西 | `B-9c2365ad2976` | 单手拾取，带骨架预览 |
| 两个人递东西 | `HH01_001` | 两个角色分开导入，保留世界坐标 |
| 搬箱上架 | `H-015bbfc55e1d` | 人体和箱子运动 |
| 醉酒步态 | `S-024-FW` | 100STYLE 前进行走 |
| 弹拨乐 | `上半身 演奏` | 只有上半身，不含手指、音频或乐器模型 |

## 按来源安装

需要 Python 3.10 或更高版本和 curl，在解压后的目录运行。先试用约 18 MB 的 ACCAD 数据包即可。安装器只写入索引中的动作，校验压缩包与单条文件的 SHA-256，遇到不同内容的已有文件会停止并保留原件。

```sh
python3 run.py stats
python3 run.py search "拾取箱子" --source ACCAD
python3 run.py install ACCAD
python3 run.py get A-599b93708b
python3 run.py fetch A-599b93708b
```

| 用途 | 命令 |
| --- | --- |
| 仅安装一个分包 | `python3 run.py install HOLD-01` |
| 批量安装多个来源 | `python3 run.py install HOLD KINDER EMM` |
| 已有本地 ZIP | `python3 run.py install HOLD-01 --folder "/path/to/zips"` |
| 安装 53 个开放动捕包 | `python3 run.py install all` |
| 单条获取 CMU | `python3 run.py fetch CMU-26_09` |
| 批量取用编号 | `python3 run.py batch-fetch Q046 Q011 CMU-02_03` |
| 已手动将 Clips 合并到项目 | `python3 run.py build` |
| 重新打开页面 | `python3 run.py preview` |

全部 53 个 ZIP 合计约 9 GB。安装后另有原文件和网页缓存，建议为全量安装留出 50 GB。远程取用单条分包动作时会先把所属 ZIP 缓存到 Downloads。网页重新打开后，“仅本地”显示已安装的原文件。

## Blender 与脚本

在 Blender 的脚本编辑器打开 [动作库面板.py](Blender/动作库面板.py) 并运行。回到 3D 视图按 N，打开“人物动作”。默认只列本地条目。取消“仅本地”后也能下载，较大的动作包建议先在命令行安装。脚本会导入独立骨架，已有角色仍需重定向。可直接打开 [Q.blend](Blender/Q.blend)、[R.blend](Blender/R.blend) 和 [P.blend](Blender/P.blend) 查看三套动作。

用 `python3 run.py mcp` 启动 stdio 服务，支持 `search_motions`、`get_motion`、`fetch_motion` 和 `motion_stats`。本地添加 BVH 的示例为 `python3 run.py add "/path/to/clip.bvh" "动作标题"`。

## 来源与使用

| 分发方式 | 数量 | 说明 |
| --- | ---: | --- |
| 仓库内 GLB 与 Blender 动作 | 152 | [Quaternius 与 Kay Lousberg](Sources/sources.json)，CC0，含 12 个姿势 |
| [第一组开放动捕](开放动作来源与署名.md) | 1,463 | 100STYLE、ACCAD、MPI、BCU，详见[清单](开放动作清单.csv) |
| [第二组开放动捕](第三批来源与署名.md) | 7,477 | 七套 CC BY 4.0 数据，详见[清单](第三批新增动作.csv) |
| [CMU Graphics Lab](https://mocap.cs.cmu.edu/) | 2,181 | 仅索引与校验信息，从 [BVH 镜像](https://github.com/una-dinosauria/cmu-mocap) 取用。CMU 数据库受 NSF EIA-0196217 资助 |

按条目保留原作者、来源和相应许可，改动后注明修改。数据集各有各的使用条款。RoboMoCap 选取 294 类动作的部分录次，共 104 组双人配对。585 条轨迹含全零帧，网页预览处理了缺帧，原始文件不改动，请参照清单的建议起止帧。去重采用文件摘要、动作通道与姿态轨迹比对，剪辑或变速版本可能仍有相似内容。

公开仓库不含 Mixamo 原始动作或其预览数据。导入脚本只处理使用者自行提供的本地素材。如果导入个人数据，请将更新后的 Data/catalog.js 和动作索引.csv 也留在本机。

检索架构参考 [Open3D Hub](https://github.com/runningg0301-prog/open3d-hub)。浏览器使用 [Three.js](Sources/Three-MIT.txt)。前端源码见 [web/view.js](web/view.js)，编译产物已随仓库提供。运行 `python3 -m unittest discover -s tests -v` 检查检索、导入、分包校验和 MCP。
