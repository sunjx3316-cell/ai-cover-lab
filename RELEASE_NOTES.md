# v0.1.2-beta 音域适配更新

**已能正常制作的 Windows 离线版用户只需下载 [AI-Cover-Lab-Range-Update-v0.1.2.zip](https://github.com/sunjx3316-cell/ai-cover-lab/releases/download/v0.1.2-beta/AI-Cover-Lab-Range-Update-v0.1.2.zip)。** 更新包内含移调组件，无需重训已有声线。

1. 等制作、训练完成或保存进度，双击原目录里的 `Stop-Cover.cmd`。
2. 把更新 ZIP 解压到独立文件夹，双击其中的 `Update-Range.cmd`。
3. 选择包含 `Start-Cover.cmd` 的原安装目录。看到 `Update complete` 后，从原目录双击 `Start-Cover.cmd`。

首次安装请先下载 [v0.1.0-beta 完整离线版](https://github.com/sunjx3316-cell/ai-cover-lab/releases/tag/v0.1.0-beta)，按该页说明运行 `Install-Offline.cmd`。建议接着安装 [v0.1.1-beta 运行库修复包](https://github.com/sunjx3316-cell/ai-cover-lab/releases/tag/v0.1.1-beta)，最后应用本次更新。若出现 `fbgemm.dll` 或 WinError 126，请先修复运行库。GitHub 的 Source code 仅供开发者使用。

## 使用方法

- 默认开启「自动适配」。根据主唱和目标声线的音高分布，为本次制作选一个固定调幅。音高数据不足时保留原调。
- 伴奏和和声跟随主唱调性，优先选择移调幅度较小的等效音区。例如主唱升 7 个半音时，伴奏降 5 个半音。主唱变动整八度时，伴奏保持原样。
- 「音色与混音」支持自动、关闭或手动调整共振峰。自动值随主唱调幅变化。
- 从有人声的位置点「对比试听 15 秒」。若无需调整，仅输出一个版本。整首会重新估算音域，想沿用试听的调幅可改为「手动」并填入状态栏显示的半音数。

本次更新只替换应用代码和移调组件，不附带歌曲、声线权重或训练素材。已有引擎及模型沿用各自的授权条件，YingMusic 权重限非商业使用（CC BY-NC 4.0）。

# v0.1.1-beta：Windows 运行库修复更新

这是针对 v0.1.0-beta 的离线更新包，不能单独启动。完整基础安装包仍在旧版 Release。

- 官方 PyTorch / torchaudio 升至 2.4.1、torchvision 升至 0.19.1，保持 CUDA 12.4。
- 修复旧版 PyTorch 在部分 Windows 电脑上无法加载 `fbgemm.dll` 的已知问题。
- 启动时检查运行库，优先加载已有的应用内 MSVC DLL，不向 System32 写文件。
- 更新前校验所有分卷及完整官方轮子的 SHA256；失败回滚，不改动模型、训练数据和成品音频。

下载修复 ZIP 和全部 5 个 `.whl.partXX` 附件，放在同一目录；解压 ZIP，保持分卷位于解压文件夹旁。
先用旧目录的 `Stop-Cover.cmd` 结束任务，再运行修复文件夹内的 `Update-Runtime.cmd`，选择原安装目录。
更新期间至少需要 20 GiB 可用空间。完成后从原目录启动 `Start-Cover.cmd`。

验证范围：回归测试、官方二进制 PE 导入检查、隔离安装目录中的实际 DLL 加载路径检查，以及本机 NVIDIA GPU 音频转换与三轨分离。
这不是全新 Windows 虚拟机上的验证；仍需要 Windows 10/11 x64 和兼容的 NVIDIA 驱动。

# AI Cover Lab v0.1.0-beta

Windows x64 完整离线测试版，包含分离、RVC 声线训练、参考转换和已授权的“凑企鹅”第 25 轮推理模型。
不包含原始录音、训练素材、歌曲成品或该声线的续训检查点。

## 下载与启动

1. 下载所有 `AI-Cover-Lab-Windows-offline.zip.partNN` 分卷、`offline-manifest.json`、`Install-Offline.cmd` 和 `install-offline.ps1`，放在同一文件夹。
2. 双击 `Install-Offline.cmd`。脚本校验分卷与完整 ZIP，合并并解压，无需另装解压工具，也不联网下载组件。
3. 打开解压出的 `AI-Cover-Lab` 文件夹，双击 `Start-Cover.cmd`，等待本地网页打开。
4. 选择声线库中的“凑企鹅 · 25轮”，上传歌曲制作。结束后可双击 `Stop-Cover.cmd` 关闭该目录的服务；训练时优先在网页中保存后停止。

完整包体积较大，合并和解压需要额外磁盘空间。安装目录不能是已有目录，避免覆盖你的模型和素材。
GitHub 自动生成的 Source code 不是完整运行包。

## 环境

无需预装 Python、Git 或 CUDA Toolkit，但仍需兼容 CUDA 12.4 的 NVIDIA 驱动。
已测试 RTX 4060 Laptop 8 GB；其他硬件的速度与可用批量可能不同。
当前不提供 CPU-only、macOS 或 Linux 的即用 Release。
启动器自动选择 7867–7886 中的空闲本地端口。

本版本未做代码签名。遇到系统安全提示先核验来源和 SHA256，不要关闭系统安全保护。
“凑企鹅”仅附带推理权重和索引，不能从该包继续原作者的训练；训练你自己的声线需新建项目。

## 许可

本项目原创 UI 和编排代码使用 MIT。第三方引擎、运行库和模型不是统一 MIT 许可。
YingMusic 权重采用 CC BY-NC 4.0，因此附带这些权重的流程仅限非商业使用，并须遵守署名等要求。
其他组件的原始许可和对应源码信息保留在包内；见 `THIRD_PARTY.md`、`MODEL_CARD.md` 和 `LICENSES`。
声线权利说明基于发布者的授权确认，不代表独立法律审查或官方背书。
