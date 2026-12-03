# AI 模型场景排行榜

GitHub Pages 静态站点。默认每天约 **10:23（北京时间）** 检查 Arena 数据，抓取成功后重新发布。站点公开数据无需 API Key。页面显示站点刷新时间和各榜单上游发布日期。

## 部署到 GitHub Pages

1. 创建 GitHub 仓库。将本部署目录的内容放在仓库根目录，保留 `.github/workflows/pages.yml` 的路径。如果仓库已有 Pages 部署流程，请将本站接入原流程或用此流程替换它，避免两个流程同时发布。
2. 在仓库 **Settings → Pages → Build and deployment → Source** 选择 **GitHub Actions**。
3. 在 **Actions → Refresh model rankings and deploy Pages → Run workflow** 选择默认分支并运行。部署成功后，任务中的 `github-pages` 环境会显示站点链接。

推送默认分支、手动运行工作流和每日定时任务都会刷新站点。如果上游下载或数据校验失败，部署步骤不会执行，访问者仍可看到最近一次成功发布的版本。可在 **Actions** 查看失败日志并重新运行。GitHub 可能延迟定时任务。公开仓库连续 60 天没有活动时，GitHub 会停用定时任务，可在 **Actions** 重新启用。

## 本地预览和刷新

直接用浏览器打开 `site/index.html` 即可预览包内的榜单快照。要在本地更新，在项目根目录用 Python 3.12 运行：

```shell
python -m pip install -r requirements.txt
python scripts/update_leaderboards.py
```

更新脚本读取同一数据集版本中的各个 `latest` 分区，生成 `site/data/leaderboards.js`。页面使用相对路径，适用于 GitHub Pages 的用户主页和仓库子路径。只发布 `site/` 目录中的内容。要调整每日刷新时间，在 `.github/workflows/pages.yml` 修改 `cron`（UTC）和 `site/index.html` 中的时间说明。

## 榜单范围

站点收录 Arena 的 14 个场景，每榜最多显示 10 个条目。当前综合用途卡使用 Arena 的 Expert 分类。Artificial Analysis 的综合能力和速度，以及 SuperCLUE 的中文综合评测，保留原榜链接。开放权重卡按 Arena 的模型许可列筛选，部署前请以发布方许可证为准。

榜单数据来自 [Arena Leaderboard Dataset](https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset)，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 提供。本站对数据进行了分类选择、截取和格式调整。成本与开放权重卡重新排序。
