#!/bin/sh
# 送达程序示例。复制为 scripts/machine_bridge.sh 后再实现。
# 发布脚本不会自动使用本示例文件。
#
# 契约：
#   machine_bridge.sh ping
#     生图电脑可达就马上退出 0；不可达就马上非 0。
#     不要等待出图，也不要去连生图服务。
#   machine_bridge.sh generate --inbox <inbox.json> --out <out_dir>
#     把收件箱送到生图电脑，运行：
#       powershell -File D:\ComfyUI\today_one_gen.ps1 -Inbox <inbox.json> -OutDir <out_dir>
#     再把 status.json 以及 cover.webp 或 cover.jpg 取回到 <out_dir>。
#     取回了 status.json 就退出 0，哪怕里面记录的是失败。
#     电脑中途不可达退出 10。文件没有取回退出 1。
#
# 收件箱在项目侧的约定路径（不要写进公开页）：
#   /workspace/team/projects/今日一条/inbox/YYYY-MM-DD.json
#
# 若发布就在生图电脑上跑，可以不写送达程序，改用：
#   python scripts/publish.py --inbox <inbox.json> --local

echo "尚未配置送达程序。请按脚本头部的契约实现，或在生图电脑上使用 --local。" >&2
exit 1
