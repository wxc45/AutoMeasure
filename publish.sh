#!/bin/sh
# 发布到 GitHub
#   用法：./publish.sh [github用户名] [仓库名]
#   用户名不传时自动从 SSH 登录信息里取；仓库名默认 AutoMeasure
#   前提：远程空仓库已存在（不要勾选 README / .gitignore / License，否则会与本地提交冲突）
set -e
cd "$(dirname "$0")"

detect_user() {
  ssh -o StrictHostKeyChecking=accept-new -o BatchMode=yes -T git@github.com 2>&1 \
    | sed -n 's/^Hi \([A-Za-z0-9_-]*\)!.*/\1/p' | head -1
}

GH_USER="${1:-$(detect_user)}"
REPO="${2:-AutoMeasure}"
BRANCH="$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo main)"

if [ -z "$GH_USER" ]; then
  echo "无法确定 GitHub 用户名（SSH 未配置时请显式传入）："
  echo "  ./publish.sh <用户名> [仓库名]"
  exit 1
fi

echo "目标：https://github.com/$GH_USER/$REPO"

if command -v gh >/dev/null 2>&1; then
  if gh repo view "$GH_USER/$REPO" >/dev/null 2>&1; then
    echo "仓库已存在，直接推送..."
    git remote remove origin 2>/dev/null || true
    git remote add origin "git@github.com:$GH_USER/$REPO.git"
    git push -u origin "$BRANCH"
  else
    echo "使用 gh 创建仓库并推送..."
    gh repo create "$REPO" --public --source=. --remote=origin --push \
      --description "自动量测流程助手：报表解析 → 测试命令生成 → 工程任务注册 → 结果回填"
  fi
  exit 0
fi

if [ -f "$HOME/.ssh/id_ed25519.pub" ] || [ -f "$HOME/.ssh/id_rsa.pub" ]; then
  REMOTE="git@github.com:$GH_USER/$REPO.git"
else
  REMOTE="https://github.com/$GH_USER/$REPO.git"
fi

if ! git ls-remote --heads "$REMOTE" >/dev/null 2>&1; then
  echo
  echo "远程仓库不存在或无权访问。请先在 GitHub 创建一个空仓库："
  echo "  https://github.com/new?name=${REPO}"
  echo "  仓库名 ${REPO} / Public / 不要勾选 README、.gitignore、License"
  echo "建好后重新执行本脚本即可。"
  exit 1
fi

git remote remove origin 2>/dev/null || true
git remote add origin "$REMOTE"
git push -u origin "$BRANCH"
echo
echo "完成：https://github.com/$GH_USER/$REPO"
