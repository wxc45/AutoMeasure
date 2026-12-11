#!/bin/sh
# 首次发布到 GitHub
#   用法：./publish.sh <github用户名> [仓库名]
#   前提：已在 GitHub 上建好空仓库（不要勾选 README / .gitignore / License）
set -e
cd "$(dirname "$0")"

GH_USER="${1:?用法: ./publish.sh <github用户名> [仓库名]}"
REPO="${2:-AutoMeasure}"
BRANCH="$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo main)"

if command -v gh >/dev/null 2>&1; then
  echo "使用 gh 创建仓库并推送..."
  gh repo create "$REPO" --public --source=. --remote=origin --push \
    --description "自动量测流程助手：报表解析 → 测试命令生成 → 工程任务注册 → 结果回填"
  gh repo view --web
  exit 0
fi

echo "未检测到 gh，使用 git 推送（需先在 GitHub 建好空仓库 $GH_USER/$REPO）"
git remote remove origin 2>/dev/null || true
git remote add origin "https://github.com/$GH_USER/$REPO.git"
git push -u origin "$BRANCH"
echo
echo "完成：https://github.com/$GH_USER/$REPO"
