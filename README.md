# 今日一条

每天一张可打开、可分享的学习卡片。站点是静态 HTML 和 CSS，手机优先，不使用前端框架，也不加载外部字体。配图只在楠哥的电脑 `DESKTOP-H24FF1A` 上生成，再把图片文件取回来。页面和这个仓库里的发布过程都不连接本机生图服务。

Qwen Image 2.1 使用 Qwen Research License，仅供研究与评估。个人预览可以。这里不做商用宣传。

第一版不接微信，也不接 MiniMax H3。

## 这版做了什么

- `site/`：可预览的静态站。当天入口是 `site/index.html`，稳定地址是 `site/cards/YYYY-MM-DD/`。
- 分享、复制链接和 `og:url` 都使用带日期的地址 `https://blues-yang115.github.io/today-one/cards/YYYY-MM-DD/`，不用站点根路径。
- 有图、无图都保留同样高的正方形封面位。无图时公开文案是「今日暂无配图：」加上原因类别。
- `scripts/publish.py`：读取收件箱，能送到电脑就生图并取回，电脑不在就立刻无图发布，然后写出当日页面和当天入口。
- `scripts/today_one_gen.ps1`：本机生图脚本的副本。真正执行的是 `D:\ComfyUI\today_one_gen.ps1`。
- `scripts/update_pages_branch.py` 和 `.github/workflows/update-pages.yml`：所有者确认之后，把 `site/` 更新到 `gh-pages` 分支。本次没有启用 GitHub Pages，也没有合并到 `main`。

五种情况都会出卡，公开页只写原因类别：

| 情况 | 记录里的 error_code | 公开文案 |
| --- | --- | --- |
| 电脑未开机，或没有配置送达 | MACHINE_UNREACHABLE | 今日暂无配图：电脑未开机 |
| 生图服务 90 秒内没就绪 | SERVICE_NOT_READY | 今日暂无配图：生图服务未就绪 |
| 缺少提示词或生成报错 | GENERATION_ERROR | 今日暂无配图：配图生成失败 |
| 出图超过 1800 秒 | GENERATION_TIMEOUT | 今日暂无配图：配图生成超时 |
| 图片或状态没有取回 | SYNC_FAILED | 今日暂无配图：图片同步失败 |

详细原因写在 `logs/YYYY-MM-DD.json`，不放进公开页。公开页不出现本机路径、端口、机器名或堆栈。

## 示例数据

`examples/inbox/2026-12-02.json` 是设计稿里的示例选题，不是真实报道。无图降级的同一张示例在 `examples/preview-degraded/`，原因是「电脑未开机」。设计稿文案的检查放在这些示例上。

`site/` 里是已经公开的 2026-12-02 正式卡片。标题、摘要、原文链接和封面以页面和 `data/2026-12-02.json` 为准。`logs/2026-12-02.json` 没有 `sample` 字段。

日期按 Asia/Shanghai 计算。2026-12-02 是星期三，页面上写「2026年12月2日 星期三」。

## 本地预览

在仓库根目录：

```bash
python3 -m http.server 8765
```

- 正式卡片：<http://127.0.0.1:8765/site/>
- 同一张卡的稳定路径：<http://127.0.0.1:8765/site/cards/2026-12-02/>
- 无图降级示例：<http://127.0.0.1:8765/examples/preview-degraded/>

也可以只看正式站点目录：

```bash
cd site && python3 -m http.server 8765
```

然后打开 <http://127.0.0.1:8765/> 和 <http://127.0.0.1:8765/cards/2026-12-02/>。

点「阅读原文」会打开这张卡的原文链接。点「复制链接」应出现「链接已复制」，剪贴板里是 `https://blues-yang115.github.io/today-one/cards/2026-12-02/`，不是站点根。点「分享」时，支持系统分享就用这个带日期的地址；取消分享不会再复制。

## 怎么验证

```bash
python3 -m unittest discover -s tests -v
```

测试覆盖五种降级、分享地址、公开页不泄露内部信息，以及在未确认前拒绝更新 `gh-pages`。本机脚本在装有 `pwsh` 时会再跑缺少提示词、服务未就绪、生成失败、超时，以及「目录不能当成图片」。不需要真的等 1800 秒。

用一份假的状态也可以在本地重新生成页面，例如无图发布：

```bash
python3 scripts/publish.py \
  --inbox examples/inbox/2026-12-02.json \
  --assume-offline \
  --as-today \
  --no-team-log
```

这会改写 `site/`。当前仓库里的 `site/` 是正式卡片。用设计稿封面只适合本地查看示例收件箱：

```bash
python3 scripts/publish.py \
  --inbox examples/inbox/2026-12-02.json \
  --sample-cover template/assets/cover-demo.webp \
  --as-today \
  --no-team-log
```

## 本机脚本怎么装

1. 把 `scripts/today_one_gen.ps1` 复制为 `D:\ComfyUI\today_one_gen.ps1`。
2. 保持已有的 `D:\ComfyUI\qwen_gen.py` 可用。便携安装如果有 `D:\ComfyUI\python_embeded\python.exe`，脚本会优先用它，也可以用 `-Python` 指定解释器。
3. 在生图电脑上发布当天卡片：

```text
python scripts\publish.py --inbox <inbox.json> --local
```

`--local` 会调用：

```text
powershell -File D:\ComfyUI\today_one_gen.ps1 -Inbox <inbox.json> -OutDir <out_dir>
```

脚本读取收件箱里的 `image_prompt` 和 `date`。先访问本机 `http://127.0.0.1:8188/system_stats`，90 秒内没有就绪就记下 `SERVICE_NOT_READY` 并结束。就绪后调用：

```text
D:\ComfyUI\qwen_gen.py "<prompt>" --size 1024x1024 --steps 25 --out <out_dir>\.qwen-out
```

`--out` 是目录。图片会写进这个目录，或者写进 ComfyUI 自己的输出目录，文件名可能是 `Qwen21_` 开头的 PNG。脚本只把普通图片文件当成成功结果，再压成 WebP，压不成则用高质量 JPEG，长边不超过 1024。成功时 `status.json` 的 `ok` 为 true，`image_file` 为 `cover.webp` 或 `cover.jpg`。出图时限 1800 秒，从开始生成算起。无论成败都写 `status.json`。

项目侧收件箱的约定路径是 `/workspace/team/projects/今日一条/inbox/YYYY-MM-DD.json`。这个路径只写在脚本和这篇说明里。提示词模板在 `template/image-prompt.template.txt`，画面里不要出字。

发布如果跑在别的机器上，按 `scripts/machine_bridge.example.sh` 顶部的契约写一个送达程序，保存为 `scripts/machine_bridge.sh`（该文件已被 git 忽略），或设置 `TODAY_ONE_BRIDGE`。送达程序负责把收件箱送过去、跑上面的 PowerShell、再把 `status.json` 和封面取回。探测要在几秒内返回。电脑不在线时，发布脚本立刻无图出卡，不会去等 1800 秒。

## 第一次合并和 Pages

站点代码走这个 PR。第一次合并到 `main`，以及打开 GitHub Pages，都要等所有者确认。这次没有合并，也没有改仓库的 Pages 设置。

确认之后：

1. 把 GitHub Pages 的源设为 `gh-pages` 分支、目录选根目录。不要用 `main` 的根目录，这样 `logs/` 不会被当成网页。
2. 在仓库的 Actions 变量里把 `PAGES_APPROVED` 设为 `true`。

这之后，`main` 上的 `site/` 或 `data/` 有更新时，工作流会把 `site/` 提交到 `gh-pages`。当天的页面和图片可以这样自动上去，不必每天再确认一次合并。变量还没设成 `true` 时，工作流只记一句话并结束，不会推分支。

也可以手动更新，同样不会强推：

```bash
PAGES_APPROVED=true python3 scripts/update_pages_branch.py --approved --push
```

未确认时脚本会拒绝，并且不会去改 Pages 设置。

## 目录

```text
site/                         公开页面
  index.html                  当天入口
  cards/YYYY-MM-DD/           稳定地址
  og-default.webp             无图时的链接预览图
data/YYYY-MM-DD.json          卡片公开字段
logs/YYYY-MM-DD.json          运行记录，不从公开页链接
scripts/                      发布脚本、本机脚本副本、Pages 分支更新
template/                     卡片模板、样式、提示词模板
examples/                     示例收件箱和无图预览
```

老秀才每天把选题写入收件箱：`date`、`title`、`summary`、`source_url`、`image_prompt`。没有 `image_prompt` 时按「配图生成失败」出卡，运行记录里写明缺少提示词。
