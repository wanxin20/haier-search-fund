# 内嵌 gitbash 体积裁剪实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 物理删除 `haier_agent/packaging/gitbash/` 中 Claude CLI 不调用的 ~220 MB 冗余组件,把 gitbash 从 398 MB 压到 ~178 MB,使最终单 EXE 缩小约 45%。

**Architecture:** 分 6 批增量删除 → 每批后用裁剪后的 `bin/bash.exe` 直接冒烟测试 bash + git core 命令 → 最后跑一次 PyInstaller 端到端打包并实测 GOS.exe。每批独立可还原(预先备份 tar 包)。

**Tech Stack:** bash 脚本 + 标准 GNU 命令(rm, du, tar)+ Git for Windows + PyInstaller。无新增依赖。

**关联设计文档:** `docs/superpowers/specs/2026-04-16-gitbash-trim-design.md`

**提交策略:** 本计划**全程不 commit**。所有删除留在工作区,Task 8 完成后由用户决定如何提交(可一次性合并提交,或暂不入库)。

---

## 文件结构

| 路径 | 动作 | 说明 |
|---|---|---|
| `haier_agent/packaging/gitbash/` | 修改(物理删除) | 当前 398MB,裁剪后 ~178MB |
| `haier_agent/packaging/_trim_gitbash.sh` | 临时创建 → Task 8 删除 | 一次性裁剪脚本,不入库 |
| `$TEMP/gitbash-backup-YYYYMMDD.tar.gz` | 临时创建 | 本地保险备份,不入库,不动 |

不修改任何 Python/spec 代码 — `_setup_git_bash_env()` 仍能找到 `bin/bash.exe`,`check_bundled_gitbash()` 校验的 4 个文件全保留。

---

## Task 1: 备份 + 创建空裁剪脚本

**Files:**
- Create: `haier_agent/packaging/_trim_gitbash.sh`(空骨架)
- Backup: `$TEMP/gitbash-backup-YYYYMMDD.tar.gz`(本地,不入库)

- [ ] **Step 1: 确认起点状态**

```bash
cd /d/86135/Desktop/myprojects/Claw/haier-search-fund
du -sm haier_agent/packaging/gitbash | cut -f1
```

Expected: `398`(±5,以实际为准,后续报数对照)

- [ ] **Step 2: 制作完整备份**

```bash
cd haier_agent/packaging
tar czf "$TEMP/gitbash-backup-$(date +%Y%m%d).tar.gz" gitbash
ls -lh "$TEMP/gitbash-backup-"*.tar.gz
```

Expected: 一个约 150-180MB 的 tar.gz(gzip 后体积)

- [ ] **Step 3: 创建空裁剪脚本骨架**

写入 `haier_agent/packaging/_trim_gitbash.sh`:

```bash
#!/usr/bin/env bash
# 一次性裁剪脚本 — 验证通过后由 Task 8 删除,不入库。
set -euo pipefail
cd "$(dirname "$0")/gitbash"

before=$(du -sm . | cut -f1)
echo "Before: ${before} MB"

# ── 各批次 rm 在后续 Task 中追加 ──

after=$(du -sm . | cut -f1)
echo "After:  ${after} MB"
echo "Saved:  $((before - after)) MB"
```

---

## Task 2: 第 1 批 — 零风险纯减重 (~110 MB)

**Files:**
- Modify: `haier_agent/packaging/_trim_gitbash.sh`(追加第 1 批)
- Delete: `haier_agent/packaging/gitbash/usr/share/vim/`、`usr/bin/{vim,vimdiff,view,rvim,rview,ex}.exe`、`mingw64/share/{doc,zoneinfo,antiword}/`、`mingw64/bin/{git-lfs,pdftotext}.exe`、`usr/share/{fish,cygwin,applications,icons,gtk-doc,makepkg-template}/`

- [ ] **Step 1: 在脚本中追加第 1 批 rm**

把以下块追加到 `_trim_gitbash.sh` 中 `# ── 各批次 rm 在后续 Task 中追加 ──` 这行之后(保持在 `after=` 之前):

```bash
# ── 第 1 批: 纯减重 ──
rm -rf usr/share/vim
rm -f usr/bin/vim.exe usr/bin/vimdiff.exe usr/bin/view.exe \
      usr/bin/rvim.exe usr/bin/rview.exe usr/bin/ex.exe
rm -rf mingw64/share/doc
rm -f mingw64/bin/git-lfs.exe
rm -rf mingw64/share/zoneinfo
rm -f mingw64/bin/pdftotext.exe
rm -rf mingw64/share/antiword
rm -rf usr/share/fish usr/share/cygwin usr/share/applications \
       usr/share/icons usr/share/gtk-doc usr/share/makepkg-template
```

- [ ] **Step 2: 执行脚本**

```bash
bash haier_agent/packaging/_trim_gitbash.sh
```

Expected:
```
Before: 398 MB
After:  ~288 MB
Saved:  ~110 MB
```

(若 Saved 偏离 100-115MB 范围 > 10MB,停下来检查哪一行没匹配到文件。)

- [ ] **Step 3: 冒烟测试 — bash + 基础 shell**

```bash
GB="haier_agent/packaging/gitbash"
"$GB/bin/bash.exe" -c 'echo "BASH=$BASH_VERSION"; pwd; ls / | head -5'
"$GB/bin/bash.exe" -c 'sed --version | head -1; awk --version 2>&1 | head -1; grep --version | head -1'
```

Expected: 三条命令都正常输出版本号,无 "missing dll" 或 "command not found"。

- [ ] **Step 4: 冒烟测试 — git core**

```bash
"$GB/cmd/git.exe" --version
"$GB/cmd/git.exe" status
"$GB/cmd/git.exe" log --oneline -3
```

Expected: 全部正常输出。`status` 显示当前 master clean(或仅有本计划相关变更)。

---

## Task 3: 第 2 批 — Git Credential Manager + .NET UI (~30 MB)

**Files:**
- Modify: `haier_agent/packaging/_trim_gitbash.sh`(追加第 2 批)
- Delete: `mingw64/bin/{git-credential-manager*.exe, Avalonia.*.dll, libSkiaSharp.dll, libHarfBuzzSharp.dll, msalruntime*.dll, Microsoft.Identity*.dll, Microsoft.IdentityModel*.dll, av_libglesv2.dll}`

- [ ] **Step 1: 追加第 2 批 rm**

追加到脚本中(在第 1 批之后,`after=` 之前):

```bash
# ── 第 2 批: GCM + .NET UI ──
rm -f mingw64/bin/git-credential-manager*.exe
rm -f mingw64/bin/Avalonia.*.dll
rm -f mingw64/bin/libSkiaSharp.dll
rm -f mingw64/bin/libHarfBuzzSharp.dll
rm -f mingw64/bin/msalruntime*.dll
rm -f mingw64/bin/Microsoft.Identity*.dll mingw64/bin/Microsoft.IdentityModel*.dll
rm -f mingw64/bin/av_libglesv2.dll
```

- [ ] **Step 2: 执行脚本**

```bash
bash haier_agent/packaging/_trim_gitbash.sh
```

Expected:
```
Before: ~288 MB
After:  ~258 MB
Saved:  ~30 MB
```

(脚本会重新执行第 1 批的 rm,但因文件已删除,`rm -f` 静默通过。注意:Saved 显示的是相对原始 398MB 的累计,实际本批净减 ~30MB,看 Before-After 差值。)

- [ ] **Step 3: 冒烟测试 — Windows 凭据查找仍可用**

```bash
GB="haier_agent/packaging/gitbash"
ls "$GB/mingw64/libexec/git-core/git-credential-wincred.exe"   # 必须存在
"$GB/cmd/git.exe" config --global --get-all credential.helper || echo "(no helper configured, ok)"
```

Expected: `git-credential-wincred.exe` 存在(GCM 删了不影响 wincred);`git config` 正常返回。

---

## Task 4: 第 3 批 — git-gui / Tk + Tk 库目录 (~13 MB)

**Files:**
- Modify: `haier_agent/packaging/_trim_gitbash.sh`(追加第 3 批)
- Delete: `cmd/{git-gui,gitk,scalar}.exe`、`mingw64/bin/{scalar.exe,tcl86.dll,tk86.dll,wish.exe,wish86.exe}`、`mingw64/libexec/git-core/{git-gui*,git-citool,gitk,scalar.exe}`、`mingw64/share/git-gui/`、`mingw64/lib/{tcl8.6,tk8.6,tcl8,thread2.8.12,reg1.3}/`、`mingw64/lib/{tclConfig.sh,tkConfig.sh}`

- [ ] **Step 1: 追加第 3 批 rm**

追加到脚本中:

```bash
# ── 第 3 批: git-gui / Tk / scalar (含库目录) ──
rm -f cmd/git-gui.exe cmd/gitk.exe cmd/scalar.exe
rm -f mingw64/bin/scalar.exe
rm -f mingw64/bin/tcl86.dll mingw64/bin/tk86.dll
rm -f mingw64/bin/wish.exe mingw64/bin/wish86.exe
rm -f mingw64/libexec/git-core/git-gui \
      mingw64/libexec/git-core/git-gui--askpass \
      mingw64/libexec/git-core/git-gui--askyesno \
      mingw64/libexec/git-core/git-gui.tcl \
      mingw64/libexec/git-core/git-citool \
      mingw64/libexec/git-core/gitk \
      mingw64/libexec/git-core/scalar.exe
rm -rf mingw64/share/git-gui
rm -rf mingw64/lib/tcl8.6 mingw64/lib/tk8.6 mingw64/lib/tcl8 \
       mingw64/lib/thread2.8.12 mingw64/lib/reg1.3
rm -f mingw64/lib/tclConfig.sh mingw64/lib/tkConfig.sh
```

- [ ] **Step 2: 执行脚本**

```bash
bash haier_agent/packaging/_trim_gitbash.sh
```

Expected:
```
Before: ~258 MB
After:  ~245 MB
Saved:  累计 ~153 MB
```

本批净减 ~13MB(DLL ~3.4MB + lib 目录 ~6.8MB + git-core 副本 ~3MB)。

- [ ] **Step 3: 冒烟测试 — git core 不依赖 Tk**

```bash
GB="haier_agent/packaging/gitbash"
"$GB/cmd/git.exe" diff HEAD~1 -- README.md 2>&1 | head -10 || echo "(no README diff, ok)"
"$GB/cmd/git.exe" merge-base HEAD HEAD
"$GB/cmd/git.exe" rev-parse HEAD
"$GB/bin/bash.exe" -c 'which wish 2>&1 || echo "wish removed (expected)"'
```

Expected: 前 3 条命令无报错;最后 1 条输出 `wish removed (expected)`。

---

## Task 5: 第 4 批 — 服务端协议 / 罕用子命令 + SVN 运行时 (~21 MB)

**Files:**
- Modify: `haier_agent/packaging/_trim_gitbash.sh`(追加第 4 批)
- Delete: `mingw64/libexec/git-core/{git-daemon,git-http-{backend,fetch,push},git-remote-{ftp,ftps},git-imap-send}.exe`、`mingw64/libexec/git-core/{git-svn,git-send-email,git-instaweb,git-quiltimport,git-request-pull}`、`mingw64/libexec/git-core/mergetools/{araxis,...,xxdiff}`、`usr/bin/msys-svn_*.dll`(18 个)、`usr/bin/{msys-apr-1-0,msys-aprutil-1-0,msys-serf-1-0}.dll`

- [ ] **Step 1: 追加第 4 批 rm**

追加到脚本中:

```bash
# ── 第 4 批: 服务端 / 罕用 / SVN 运行时 ──
rm -f mingw64/libexec/git-core/git-daemon.exe
rm -f mingw64/libexec/git-core/git-http-backend.exe
rm -f mingw64/libexec/git-core/git-http-fetch.exe
rm -f mingw64/libexec/git-core/git-http-push.exe
rm -f mingw64/libexec/git-core/git-remote-ftp.exe
rm -f mingw64/libexec/git-core/git-remote-ftps.exe
rm -f mingw64/libexec/git-core/git-imap-send.exe
rm -f mingw64/libexec/git-core/git-svn \
      mingw64/libexec/git-core/git-send-email \
      mingw64/libexec/git-core/git-instaweb \
      mingw64/libexec/git-core/git-quiltimport \
      mingw64/libexec/git-core/git-request-pull
for tool in araxis bc codecompare deltawalker diffmerge diffuse ecmerge emerge \
            examdiff guiffy gvimdiff kdiff3 kompare meld nvimdiff opendiff \
            p4merge smerge tkdiff tortoisemerge vimdiff vscode winmerge xxdiff; do
  rm -f "mingw64/libexec/git-core/mergetools/$tool"
done
rm -f usr/bin/msys-svn_*.dll
rm -f usr/bin/msys-apr-1-0.dll usr/bin/msys-aprutil-1-0.dll
rm -f usr/bin/msys-serf-1-0.dll
```

- [ ] **Step 2: 执行脚本**

```bash
bash haier_agent/packaging/_trim_gitbash.sh
```

Expected:
```
Before: ~245 MB
After:  ~224 MB
Saved:  累计 ~174 MB
```

本批净减 ~21MB(server protos + svn 子命令 ~17MB + svn/apr/serf 运行时 ~3.9MB)。

- [ ] **Step 3: 冒烟测试 — HTTPS smart 协议仍可用(关键!)**

```bash
GB="haier_agent/packaging/gitbash"
ls "$GB/mingw64/libexec/git-core/git-remote-http.exe"    # 必须存在
ls "$GB/mingw64/libexec/git-core/git-remote-https.exe"   # 必须存在
"$GB/cmd/git.exe" ls-remote http://52.130.75.20:12888/r/haier/haier-search-fund.git HEAD
"$GB/bin/bash.exe" -c 'ls usr/bin/msys-svn*.dll 2>&1 | head -3 || echo "svn dll removed (expected)"'
```

Expected: 前两条 ls 输出文件;`ls-remote` 返回 master HEAD 的 SHA(若网络受限,返回 connection 错误而非 "git-remote-http: not found" 也算 PASS);最后 1 条输出 `svn dll removed (expected)`。

---

## Task 6: 第 5 批 — Perl 运行时(含 lib/perl5 主体)(~40 MB · 中风险)

**Files:**
- Modify: `haier_agent/packaging/_trim_gitbash.sh`(追加第 5 批)
- Delete: `usr/bin/{perl.exe,msys-perl5_38.dll}`、`usr/lib/perl5/`(关键!20MB 主体)、`usr/share/perl5/`、`mingw64/share/perl5/`

- [ ] **Step 1: 追加第 5 批 rm**

追加到脚本中:

```bash
# ── 第 5 批: Perl 运行时(含 lib/perl5 主体) ──
rm -f usr/bin/perl.exe usr/bin/msys-perl5_38.dll
rm -rf usr/lib/perl5
rm -rf usr/share/perl5
rm -rf mingw64/share/perl5
```

- [ ] **Step 2: 执行脚本**

```bash
bash haier_agent/packaging/_trim_gitbash.sh
```

Expected:
```
Before: ~224 MB
After:  ~184 MB
Saved:  累计 ~214 MB
```

本批净减 ~40MB(perl exe+dll ~3.6MB + usr/lib/perl5 ~20MB + usr/share/perl5 ~16MB + mingw 端 ~0.3MB)。

- [ ] **Step 3: 冒烟测试 — 关键 git 子命令仍工作(无 perl)**

```bash
GB="haier_agent/packaging/gitbash"
"$GB/cmd/git.exe" add --help | head -3                       # add 是 C 实现
"$GB/cmd/git.exe" rebase --help | head -3                    # rebase 新版 C 实现
"$GB/cmd/git.exe" stash list                                 # stash 是 C 实现
"$GB/cmd/git.exe" diff --stat HEAD~1 HEAD 2>&1 | head -5     # diff 是 C 实现
"$GB/bin/bash.exe" -c 'which perl && echo "PERL STILL HERE!" || echo "perl removed (expected)"'
```

Expected: 前 4 条 git 命令正常输出(--help 显示帮助首行,stash/diff 给结果或 "No stash entries");最后 1 条输出 `perl removed (expected)`。

---

## Task 7: 第 6 批 — 终端 GUI / MSYS2 调试工具 (~6 MB)

**Files:**
- Modify: `haier_agent/packaging/_trim_gitbash.sh`(追加第 6 批)
- Delete: `usr/bin/{mintty,winpty,winpty-agent,winpty-debugserver,strace,rebase,cygcheck,cygwin-console-helper,tig,dash}.exe` + `usr/bin/winpty.dll` + `usr/lib/winpty.lib` + `usr/share/mintty/` + `cmd/tig.exe` + `mingw64/share/licenses/` + `usr/share/licenses/`

- [ ] **Step 1: 追加第 6 批 rm**

追加到脚本中:

```bash
# ── 第 6 批: 终端 GUI / MSYS2 调试 ──
rm -f usr/bin/mintty.exe
rm -rf usr/share/mintty
rm -f usr/bin/winpty.exe usr/bin/winpty-agent.exe usr/bin/winpty-debugserver.exe
rm -f usr/bin/winpty.dll
rm -f usr/lib/winpty.lib
rm -f usr/bin/strace.exe usr/bin/rebase.exe \
      usr/bin/cygcheck.exe usr/bin/cygwin-console-helper.exe
rm -f usr/bin/tig.exe cmd/tig.exe
rm -f usr/bin/dash.exe
rm -rf mingw64/share/licenses usr/share/licenses
```

- [ ] **Step 2: 执行脚本**

```bash
bash haier_agent/packaging/_trim_gitbash.sh
```

Expected:
```
Before: ~184 MB
After:  ~178 MB
Saved:  累计 ~220 MB
```

- [ ] **Step 3: 冒烟测试 — bash headless 调用仍正常(无 mintty/winpty)**

```bash
GB="haier_agent/packaging/gitbash"
"$GB/bin/bash.exe" -c 'echo $BASH_VERSION; pwd; ls / | head -5'
"$GB/bin/bash.exe" -c 'echo "stdin works"; cat <<EOF
hello
world
EOF'
"$GB/bin/bash.exe" -c 'which mintty 2>&1 || echo "mintty removed (expected)"'
"$GB/bin/bash.exe" -c 'which strace 2>&1 || echo "strace removed (expected)"'
```

Expected: 前 2 条 bash 调用正常(stdin/heredoc 工作);最后 2 条输出 `xxx removed (expected)`。

- [ ] **Step 4: 总累计核对**

```bash
du -sm haier_agent/packaging/gitbash | cut -f1
```

Expected: `~178`(±10MB)。若超过 200MB,说明某批没生效,回看脚本输出排查。

---

## Task 8: 端到端 PyInstaller 打包验证 + 清理

**Files:**
- Run: `python haier_agent/packaging/build.py --skip-web`
- Verify: `dist/GOS.exe`
- Delete: `haier_agent/packaging/_trim_gitbash.sh`

- [ ] **Step 1: 确认 build.py 的 check_bundled_gitbash() 会通过**

裁剪后 `bin/bash.exe`、`cmd/git.exe`、`usr/bin/sh.exe`、`mingw64/bin/git.exe` 必须仍存在(都不在删除清单中,理论应通过)。

```bash
GB="haier_agent/packaging/gitbash"
ls "$GB/bin/bash.exe" "$GB/cmd/git.exe" "$GB/usr/bin/sh.exe" "$GB/mingw64/bin/git.exe"
```

Expected: 4 个文件都列出,无 "No such file"。

- [ ] **Step 2: 执行 PyInstaller 打包**

```bash
cd /d/86135/Desktop/myprojects/Claw/haier-search-fund
python haier_agent/packaging/build.py --skip-web
```

Expected: 控制台先输出 `bundled gitbash 校验通过 (XXXX 个文件)`(文件数从原 ~3000 降到 ~1200-1500),最终输出 `打包完成: dist/GOS.exe (XXX MB)`。

记录 GOS.exe 实际体积,与裁剪前对比(裁剪前应有历史构建记录;无则跳过对比)。

- [ ] **Step 3: 启动 GOS.exe + 端到端测试 Bash 工具**

启动:

```bash
"./dist/GOS.exe" &
sleep 8   # 等待 uvicorn 起来
```

打开浏览器访问前端(默认 `http://127.0.0.1:8000` 或看 `agent.log` 中 uvicorn 监听端口),登录后向 Claude 发送测试消息:

> 请用 Bash 工具列出当前工作目录的文件,然后跑 `git status`。

观察:
- 前端能正常显示 Claude 的响应
- `agent.log` 中应有 `git_bash_resolved` 事件,`path` 形如 `_MEIxxxxx\gitbash\bin\bash.exe`
- Claude 实际给出 ls + git status 的结果(说明 bash 真的跑起来了)

完成后关闭 GOS.exe(任务管理器或 `taskkill /F /IM GOS.exe`)。

- [ ] **Step 4: 删除临时裁剪脚本**

```bash
rm haier_agent/packaging/_trim_gitbash.sh
```

- [ ] **Step 5: 报告完成,等用户决定提交策略**

向用户输出最终报告:

```
裁剪完成。
- gitbash: 398 MB → ~178 MB(节省 ~220 MB)
- dist/GOS.exe: ~XXX MB(实测填入)
- 临时脚本 _trim_gitbash.sh 已删除
- 备份保留在 $TEMP/gitbash-backup-YYYYMMDD.tar.gz
- 工作区有大量 gitbash 文件删除,等待你决定是否提交
```

提交策略由用户决定,不要自动 commit。建议提交消息(供用户参考):

> `chore(packaging): trim bundled gitbash to ~178MB (save ~220MB)`

---

## 回退手册(出问题时查阅,不在主流程内)

**情形 A: 某批 Step 3 冒烟测试失败 — 单批回退**

```bash
# 1. 从备份还原 gitbash 全量
cd haier_agent/packaging
rm -rf gitbash
mkdir gitbash
tar xzf "$TEMP/gitbash-backup-"*.tar.gz -C .

# 2. 从 _trim_gitbash.sh 中删除该批的 rm 块
# 3. 重新跑前面通过的批(脚本会执行所有未删除的批)
bash haier_agent/packaging/_trim_gitbash.sh
```

**情形 B: Task 8 Step 3 端到端失败 — 全量还原**

```bash
cd haier_agent/packaging
rm -rf gitbash
tar xzf "$TEMP/gitbash-backup-"*.tar.gz -C .
# 工作区恢复到原始状态,从备份继续排查
```

**情形 C: 仅 Perl 引发问题 — 选择性还原**

```bash
cd haier_agent/packaging
tar xzf "$TEMP/gitbash-backup-"*.tar.gz \
    gitbash/usr/bin/perl.exe \
    gitbash/usr/bin/msys-perl5_38.dll \
    gitbash/usr/lib/perl5 \
    gitbash/usr/share/perl5 \
    gitbash/mingw64/share/perl5
# 同时从 _trim_gitbash.sh 删除第 5 批的 rm 块(如果脚本仍存在)
```

---

## 完成标准

- [ ] `du -sm haier_agent/packaging/gitbash` 返回 178±15 MB
- [ ] `dist/GOS.exe` 成功生成且体积比裁剪前小 ~180-220MB
- [ ] GOS.exe 启动后,Claude 通过 Bash 工具能正常执行 `ls` + `git status` 并把结果返回给前端
- [ ] `agent.log` 中 `git_bash_resolved` 事件 path 指向解压后的 gitbash
- [ ] `_trim_gitbash.sh` 已从工作区删除
- [ ] 工作区状态报告给用户,**不自动 commit**
