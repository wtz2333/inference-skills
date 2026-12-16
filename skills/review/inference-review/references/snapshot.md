# 确认版本与差异

## GitHub PR

用可用的 GitHub 工具读取目标仓库、PR 号、标题和正文、base 与 head 的完整 SHA、文件数、状态、检查和讨论。CLI 示例中的 `repo` 是 PR 所在的目标仓库，`n` 是编号。

```sh
gh pr view "$n" --repo "$repo" --json url,title,body,state,isDraft,baseRefName,baseRefOid,headRefOid,changedFiles,mergeable,statusCheckRollup
gh api --paginate "repos/$repo/pulls/$n/files?per_page=100" --jq '.[] | [.status,.previous_filename,.filename] | @tsv'
gh pr diff "$n" --repo "$repo"
gh pr view "$n" --repo "$repo" --json baseRefOid,headRefOid
```

- 比较前后的两个 SHA。检查分页后的文件数、重命名、二进制文件和截断的 patch。文件名单完整也可能缺失某些 hunk。检查状态为 pending、缺失或未知时，分别标明。
- 可以读取 Git 对象时，用审查版本的共同祖先还原分支差异。先确认本地对象与远端 SHA 一致。缺少对象时按 SHA 读取源文件，或在允许的范围内获取指定引用。PR 作者的分支名会重用，当前工作目录也可能处于其他版本。

以下命令中的 `base` 和 `head` 分别取上面核实的 `baseRefOid` 和 `headRefOid`。`path` 是相对仓库根目录的目标文件路径。

```sh
git merge-base "$base" "$head"
git diff --no-ext-diff --no-textconv --find-renames --stat "$base...$head"
git diff --no-ext-diff --no-textconv --find-renames "$base...$head"
git show "$head:$path" | nl -ba
```

分支比较使用共同祖先。用户明确要比较两个版本最终内容时用 `git diff "$base" "$head"`。单个普通提交与其父提交比较。合并提交先确定应比较的父提交。

## 本地改动

按用户指定范围选命令。若用户要求审查整个工作区，先看清单，再分别检查有区别的层次。

```sh
git rev-parse HEAD
git status --short --untracked-files=all
git diff --no-ext-diff --no-textconv --cached
git diff --no-ext-diff --no-textconv
git ls-files --others --exclude-standard -z
```

只查暂存区时用 `git show ":$path"` 读取暂存版本。审查工作区最终效果时用 `git diff HEAD` 核对合并后的差异，另读范围内的未跟踪文件。对于同时包含分支提交与本地修改的任务，从共同祖先到实际工作区检查最终结果。不要切换用户分支、覆盖文件或自动提交。

## 复审与交付

- 记录上一轮的 head、问题、触发条件和定位。对照当前 PR 全量差异，再比较前后两轮。遇到 rebase 或改换目标分支，重新计算共同祖先，避免把基线更新算给作者。
- 标明测试实际运行的版本。测试前后检查相关本地内容是否改变，包含暂存版本和未跟踪文件。不能只看文件名。不要直接执行来源不可信的 PR 代码或仓库提供的脚本。
- 交付前复查目标。发生变化时刷新受影响的差异、测试结论、讨论和行号。无法稳定确定版本时列明已读的版本、缺失的文件或讨论及影响，保留有依据的局部结论。不要发布过期意见。
