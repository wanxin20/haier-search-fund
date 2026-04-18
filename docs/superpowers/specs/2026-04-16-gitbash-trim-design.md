# 内嵌 gitbash 体积裁剪设计

## 现状分析

`haier_agent/packaging/gitbash/` 是为 PyInstaller 单文件打包内嵌的 Git for Windows PortableGit,目的是让 Claude CLI 在客户机上调用 Bash 工具时不依赖用户系统已装 Git。

当前体积 **398 MB**,接近最终 EXE 体积的全部"水分":

| 子目录 | 大小 | 主要内容 |
|---|---|---|
| `mingw64/` | 211 M | Git 二进制 + 文档 + GUI + GCM + Skia/Avalonia |
| `usr/` | 185 M | MSYS2 Unix 工具集 + Vim + Perl |
| `cmd/` | 500 K | Git/git-gui/scalar 入口 .exe |
| `etc/` | 1.5 M | profile + ssl/ssh 配置 |
| `bin/` | 144 K | bash.exe + git-bash.exe + git-cmd.exe |

### 实际使用方式

`haier_agent/engine/agent.py:124` 的 `_setup_git_bash_env()` 在每次 reasoning turn 前查找 bash 路径,设置 `CLAUDE_CODE_GIT_BASH_PATH`,Claude CLI 通过这个路径起 `bash.exe` 来执行 Bash 工具(`ls`、`cat`、`git status`、`curl` 等 shell 命令)。

**核心需求** = bash + 基础 GNU coreutils + git client + curl/openssl + ssh。
**冗余** = GUI(git-gui/gitk/Tk)、文档(adoc/HTML)、Vim、Perl、git-lfs、Git Credential Manager(.NET)、git-svn、git server 协议(daemon/http-backend/imap/ftp)。

## 设计目标

物理删除 `packaging/gitbash/` 中所有 Claude CLI 不需要的文件,把 gitbash 从 398 MB 压到 ~167 MB,**节省约 231 MB**。删除一次性入库,后续打包不增加额外步骤。

非目标:
- 不改 `_setup_git_bash_env()` 的查找逻辑(裁剪后 `bin/bash.exe` 路径仍在,代码无需动)。
- 不改 `build.py` / `haier-agent.spec` 的打包流程。
- 不动 git 历史(裁掉的字节仍在历史中,仅当前快照变小)。

## 删除清单

### 第 1 批 — 零风险纯减重 (~110 MB)

| 路径 | 类型 | 大小 |
|---|---|---|
| `usr/share/vim/` | Vim 资源(语法/帮助) | 42 M |
| `usr/bin/{vim,vimdiff,view,rvim,rview,ex}.exe` | Vim 6 个二进制 | 23 M |
| `mingw64/share/doc/` | Git HTML/AsciiDoc 文档 | 24 M |
| `mingw64/bin/git-lfs.exe` | Git LFS | 13 M |
| `mingw64/share/zoneinfo/` | 时区数据(Windows 自带) | 5.6 M |
| `mingw64/bin/pdftotext.exe` | PDF 提取 | 1.5 M |
| `mingw64/share/antiword/` | 老 Word 解析 | 373 K |
| `usr/share/{fish,cygwin,applications,icons,gtk-doc,makepkg-template}/` | 桌面/集成元数据 | 580 K |

### 第 2 批 — Git Credential Manager + .NET UI (~30 MB)

GCM 是 Microsoft 提供的图形化凭据管理器,弹窗让用户登录 GitHub/Azure。Claude CLI 走的是仓库自带 token 或 SSH key,不会调用 GCM。

| 路径 | 说明 |
|---|---|
| `mingw64/bin/git-credential-manager.exe` | GCM 主程序 |
| `mingw64/bin/Avalonia.*.dll` | Avalonia .NET UI 框架(GCM 用) |
| `mingw64/bin/libSkiaSharp.dll` | Skia 图形(9.4 M) |
| `mingw64/bin/libHarfBuzzSharp.dll` | 字体渲染(1.6 M) |
| `mingw64/bin/msalruntime.dll` + `msalruntime_x86.dll` | MSAL Microsoft 身份运行时 |
| `mingw64/bin/Microsoft.Identity.Client*.dll` + `Microsoft.IdentityModel*.dll` | MS 身份库 |
| `mingw64/bin/av_libglesv2.dll` | OpenGL ES(GCM 渲染) |

### 第 3 批 — git-gui / Tk / scalar (~13 MB)

| 路径 | 说明 |
|---|---|
| `cmd/{git-gui,gitk,scalar}.exe` | 入口快捷方式 |
| `mingw64/bin/scalar.exe` | scalar 大仓库工具 |
| `mingw64/bin/{tcl86,tk86}.dll` | Tcl/Tk 解释器(只给 git-gui 用) |
| `mingw64/bin/{wish,wish86}.exe` | wish Tk shell |
| `mingw64/libexec/git-core/{git-gui,git-gui--askpass,git-gui--askyesno,git-gui.tcl,git-citool,gitk,scalar.exe}` | git-core 中的副本 |
| `mingw64/share/git-gui/` | git-gui 资源 |
| `mingw64/lib/{tcl8.6,tk8.6,tcl8,thread2.8.12,reg1.3}/` | Tcl/Tk 运行时库目录(~6.8 MB,DLL 删了之后纯垃圾) |
| `mingw64/lib/{tclConfig.sh,tkConfig.sh}` | Tcl/Tk 构建配置(~10 KB) |

### 第 4 批 — 服务端协议 / 罕用子命令 + SVN 运行时 (~21 MB)

项目仓库走 HTTP smart 协议(`http://52.130.75.20:12888/r/...`),由 `git-remote-http(s).exe` 处理。下列均不在 Claude 调用路径上:

| 路径 | 说明 |
|---|---|
| `mingw64/libexec/git-core/git-daemon.exe` | git:// 服务端 |
| `mingw64/libexec/git-core/git-http-backend.exe` | 服务端 smart HTTP CGI |
| `mingw64/libexec/git-core/git-http-fetch.exe` | dumb HTTP 拉取(已被 smart 取代) |
| `mingw64/libexec/git-core/git-http-push.exe` | dumb HTTP 推送 |
| `mingw64/libexec/git-core/git-remote-ftp.exe` + `git-remote-ftps.exe` | FTP 协议 |
| `mingw64/libexec/git-core/git-imap-send.exe` | IMAP 发邮件 |
| `mingw64/libexec/git-core/{git-svn,git-send-email,git-instaweb,git-quiltimport,git-request-pull}` | Perl 子命令(用户体验) |
| `mingw64/libexec/git-core/mergetools/{araxis,bc,codecompare,deltawalker,diffmerge,diffuse,ecmerge,emerge,examdiff,guiffy,gvimdiff,kdiff3,kompare,meld,nvimdiff,opendiff,p4merge,smerge,tkdiff,tortoisemerge,vimdiff,vscode,winmerge,xxdiff}` | 第三方 mergetool 配置 |
| `usr/bin/msys-svn_*.dll`(18 个) | SVN 运行时库 (~3.5 MB,git-svn 已删) |
| `usr/bin/msys-apr-1-0.dll` + `msys-aprutil-1-0.dll` | Apache Portable Runtime(SVN 依赖) |
| `usr/bin/msys-serf-1-0.dll` | Serf HTTP 客户端(SVN 依赖) |

### 第 5 批 — Perl 运行时 (~40 MB)

> ⚠️ 中风险:用户已确认一并裁剪。

新版 git (2.40+) 已用 C 重写 `git add -i / -p`、`git rebase -i`、`git stash`,Perl 不再是 git 核心依赖。删除后仍可用的所有命令在第 4 节"验证步骤"里覆盖。

| 路径 | 说明 |
|---|---|
| `usr/bin/perl.exe` + `usr/bin/msys-perl5_38.dll` | Perl 解释器 |
| `usr/lib/perl5/` | Perl 核心模块库 (~20 MB,主体) |
| `usr/share/perl5/` | Perl 标准/site 库 (16 M) |
| `mingw64/share/perl5/` | mingw 端 Perl 库 (294 K) |

### 第 6 批 — 终端 GUI / MSYS2 调试工具 (~6 MB)

Claude CLI 以 headless 方式调用 bash,不需要终端模拟器、伪终端、调试工具或交互式 git 浏览器。

| 路径 | 大小 | 说明 |
|---|---|---|
| `usr/bin/mintty.exe` + `usr/share/mintty/` | 1.7 M | GUI 终端模拟器 |
| `usr/bin/winpty.exe` + `winpty-agent.exe` + `winpty-debugserver.exe` + `winpty.dll` + `usr/lib/winpty.lib` | 1.1 M | 伪终端(交互式 console 用) |
| `usr/bin/strace.exe` | 340 K | 系统调用追踪 |
| `usr/bin/rebase.exe` | 917 K | MSYS2 dll 基址重定位工具 |
| `usr/bin/cygcheck.exe` | 679 K | Cygwin 系统诊断 |
| `usr/bin/cygwin-console-helper.exe` | 262 K | Cygwin 控制台助手 |
| `usr/bin/tig.exe` + `cmd/tig.exe` | 685 K + 副本 | ncurses 交互式 git 浏览器 |
| `usr/bin/dash.exe` | 118 K | 备用 shell(有 bash 即可) |
| `mingw64/share/licenses/` + `usr/share/licenses/` | 692 K | 许可证文本 |

## 必须保留(核心命脉,不可碰)

**Bash + 基础 shell:**
- `bin/bash.exe` + `bin/git-bash.exe` + `bin/git-cmd.exe`
- `usr/bin/{bash,sh,sed,awk,gawk,grep,egrep,fgrep,find,xargs,cat,cp,mv,rm,mkdir,rmdir,ls,pwd,which,touch,chmod,chown,head,tail,sort,uniq,wc,cut,tr,echo,printf,test,true,false,env,date,sleep,kill,ps,uname,whoami,id,tar,gzip,gunzip,unzip,zip,bzip2,xz,curl,wget,ssh,ssh-keygen,ssh-add,ssh-agent,scp,sftp,nano,less,more,diff,patch,file,stat,realpath,readlink,basename,dirname,dd,sync,md5sum,sha256sum,base64,od,strings,gpg}.exe` 等
- `usr/bin/msys-2.0.dll`(MSYS2 内核 dll,所有 usr/bin 工具的运行时)
- `usr/bin/msys-{crypto-3,ssl-3,gnutls-30,sqlite3-0,p11-kit-0,zstd-1,iconv-2,gcrypt-20,unistring-5,gmp-10,nettle-8,hogweed-6,intl-8,charset-1,...}.dll`

**Git client 核心:**
- `cmd/git.exe`
- `mingw64/bin/git.exe` + `mingw64/bin/git-{receive,upload}-pack.exe` + `git-upload-archive.exe`
- `mingw64/libexec/git-core/git.exe`
- `mingw64/libexec/git-core/git-remote-http.exe` + `git-remote-https.exe`
- `mingw64/libexec/git-core/git-credential-wincred.exe`(Windows 原生凭据)
- `mingw64/libexec/git-core/{git-sh-i18n--envsubst.exe,git-filter-branch,git-merge-{octopus,one-file,resolve},git-mergetool*,git-difftool*,git-submodule,git-subtree,git-sh-setup,git-sh-i18n,git-web--browse,headless-git.exe}`
- `mingw64/share/git-core/`(模板 + helpers)
- `mingw64/share/git/`

**SSL / curl / 编码 / 压缩 dll(git http/https + msys 都依赖):**
- `mingw64/bin/{libcrypto-3-x64,libssl-3-x64,libcurl-4,libcurl-openssl-4,libiconv-2,libstdc++-6,libgcc_s_seh-1,libwinpthread-1,libintl-8,libidn2-0,libnghttp2-14,libnghttp3-1,libnghttp2-14,libp11-kit-0,libzstd,libz-1,libunistring-5,libffi-8,libtasn1-6,libgmp-10,libnettle-8,libhogweed-6,libgnutls-30,libpcre2-8-0,libsqlite3-0,libpsl-5,libbrotlicommon,libbrotlidec,libbrotlienc,...}.dll` 全部
- `mingw64/bin/openssl.exe`

**配置 + 终端 + 证书:**
- `etc/`(profile.d + ssl/certs + ssh + gitconfig + bash.bashrc 等)
- `usr/ssl/`(根证书)
- `usr/share/{terminfo,mintty,nano,awk,gnupg,git,git-core}/`

## 实施步骤

### 步骤 0 · 本地保险备份

```bash
cd /d/86135/Desktop/myprojects/Claw/haier-search-fund/haier_agent/packaging
tar czf "$TEMP/gitbash-backup-$(date +%Y%m%d).tar.gz" gitbash
```

备份**不入库**,仅保证万一裁错可单独还原某些路径。

### 步骤 1 · 编写裁剪脚本

`haier_agent/packaging/_trim_gitbash.sh`(临时一次性脚本,执行完可删):

```bash
#!/usr/bin/env bash
# 一次性裁剪脚本 — 执行后可删除自身。
set -euo pipefail
cd "$(dirname "$0")/gitbash"

before=$(du -sm . | cut -f1)
echo "Before: ${before} MB"

# ── 第 1 批 纯减重 ──
rm -rf usr/share/vim
rm -f usr/bin/{vim,vimdiff,view,rvim,rview,ex}.exe
rm -rf mingw64/share/doc
rm -f mingw64/bin/git-lfs.exe
rm -rf mingw64/share/zoneinfo
rm -f mingw64/bin/pdftotext.exe
rm -rf mingw64/share/antiword
rm -rf usr/share/{fish,cygwin,applications,icons,gtk-doc,makepkg-template}

# ── 第 2 批 GCM + .NET UI ──
rm -f mingw64/bin/git-credential-manager*.exe   # 通配 -core / -ui 等变种
rm -f mingw64/bin/Avalonia.*.dll
rm -f mingw64/bin/libSkiaSharp.dll
rm -f mingw64/bin/libHarfBuzzSharp.dll
rm -f mingw64/bin/msalruntime*.dll
rm -f mingw64/bin/Microsoft.Identity*.dll mingw64/bin/Microsoft.IdentityModel*.dll
rm -f mingw64/bin/av_libglesv2.dll

# ── 第 3 批 git-gui / Tk / scalar (含库目录) ──
rm -f cmd/{git-gui,gitk,scalar}.exe
rm -f mingw64/bin/scalar.exe
rm -f mingw64/bin/{tcl86,tk86}.dll
rm -f mingw64/bin/{wish,wish86}.exe
rm -f mingw64/libexec/git-core/{git-gui,git-gui--askpass,git-gui--askyesno,git-gui.tcl,git-citool,gitk}
rm -f mingw64/libexec/git-core/scalar.exe
rm -rf mingw64/share/git-gui
rm -rf mingw64/lib/tcl8.6 mingw64/lib/tk8.6 mingw64/lib/tcl8 \
       mingw64/lib/thread2.8.12 mingw64/lib/reg1.3
rm -f mingw64/lib/tclConfig.sh mingw64/lib/tkConfig.sh

# ── 第 4 批 服务端 / 罕用 / SVN 运行时 ──
rm -f mingw64/libexec/git-core/git-daemon.exe
rm -f mingw64/libexec/git-core/git-http-backend.exe
rm -f mingw64/libexec/git-core/git-http-fetch.exe
rm -f mingw64/libexec/git-core/git-http-push.exe
rm -f mingw64/libexec/git-core/git-remote-ftp.exe
rm -f mingw64/libexec/git-core/git-remote-ftps.exe
rm -f mingw64/libexec/git-core/git-imap-send.exe
rm -f mingw64/libexec/git-core/{git-svn,git-send-email,git-instaweb,git-quiltimport,git-request-pull}
for tool in araxis bc codecompare deltawalker diffmerge diffuse ecmerge emerge \
            examdiff guiffy gvimdiff kdiff3 kompare meld nvimdiff opendiff \
            p4merge smerge tkdiff tortoisemerge vimdiff vscode winmerge xxdiff; do
  rm -f "mingw64/libexec/git-core/mergetools/$tool"
done
rm -f usr/bin/msys-svn_*.dll
rm -f usr/bin/msys-apr-1-0.dll usr/bin/msys-aprutil-1-0.dll
rm -f usr/bin/msys-serf-1-0.dll

# ── 第 5 批 Perl 运行时(含 lib/perl5 主体) ──
rm -f usr/bin/perl.exe usr/bin/msys-perl5_38.dll
rm -rf usr/lib/perl5
rm -rf usr/share/perl5
rm -rf mingw64/share/perl5

# ── 第 6 批 终端 GUI / MSYS2 调试 ──
rm -f usr/bin/mintty.exe
rm -rf usr/share/mintty
rm -f usr/bin/winpty.exe usr/bin/winpty-agent.exe usr/bin/winpty-debugserver.exe
rm -f usr/bin/winpty.dll
rm -f usr/lib/winpty.lib
rm -f usr/bin/strace.exe usr/bin/rebase.exe usr/bin/cygcheck.exe usr/bin/cygwin-console-helper.exe
rm -f usr/bin/tig.exe cmd/tig.exe
rm -f usr/bin/dash.exe
rm -rf mingw64/share/licenses usr/share/licenses

after=$(du -sm . | cut -f1)
saved=$((before - after))
echo "After:  ${after} MB"
echo "Saved:  ${saved} MB"
```

### 步骤 2 · 执行 + 报数

```bash
bash haier_agent/packaging/_trim_gitbash.sh
```

期望输出:`Before: ~398 MB / After: ~178 MB / Saved: ~220 MB`。

### 步骤 3 · 冒烟测试(裁剪后的 bash 可用性)

直接用裁剪后的 `gitbash/bin/bash.exe` 跑命令,确认核心 shell + git 仍工作:

```bash
GB="haier_agent/packaging/gitbash"
"$GB/bin/bash.exe" -c "echo \$BASH_VERSION; ls; pwd"
"$GB/bin/bash.exe" -c "sed --version | head -1; awk --version 2>&1 | head -1; \
                       curl --version | head -1; openssl version; ssh -V"
"$GB/cmd/git.exe" --version
"$GB/cmd/git.exe" status
"$GB/cmd/git.exe" log --oneline -5
"$GB/cmd/git.exe" fetch origin --dry-run    # 测 https 远程
```

任何一条失败 → 说明对应依赖被误删,从备份还原相关路径。

### 步骤 4 · 端到端 PyInstaller 打包验证

```bash
cd haier_agent/packaging
python build.py --skip-web
```

校验:
- `check_bundled_gitbash()` 仍通过(因为 `bin/bash.exe` + `cmd/git.exe` + `usr/bin/sh.exe` + `mingw64/bin/git.exe` 全保留)
- `dist/GOS.exe` 体积应从 ~450 MB 降到 ~270 MB

启动 `dist/GOS.exe`,在前端发"列出当前目录所有文件并 git status"等指令让 Claude 调用 Bash 工具,观察 `agent.log` 中:
- `git_bash_resolved` 事件出现且 path 指向解压后的 `_MEIxxx/gitbash/bin/bash.exe`
- Bash 工具实际命令输出正常

### 步骤 5 · 清理临时脚本

```bash
rm haier_agent/packaging/_trim_gitbash.sh
```

裁剪脚本是一次性的,执行验证通过后即可删除。

是否提交、何时提交 `gitbash/` 的删除变更和本设计文档,由用户决定。建议提交消息草案:

> `chore(packaging): trim bundled gitbash to ~178MB`
>
> 删除文档/Vim/GCM/.NET UI/git-gui/Tk/服务端协议/SVN 运行时/Perl/终端 GUI 等 Claude CLI 不调用的组件,
> 单 EXE 体积预计减少 ~220MB。详见 docs/superpowers/specs/2026-04-16-gitbash-trim-design.md。

## 风险与回退

| 风险 | 监测信号 | 回退方式 |
|---|---|---|
| 误删 git http 依赖 | `git fetch` 报 "could not load ssl" 类错误 | 从备份解出 `mingw64/bin/lib*.dll` |
| 误删 bash 内置依赖 | `bash.exe` 启动报 "missing dll" | 从备份解出 `usr/bin/msys-*.dll` |
| 删 perl 后 git 子命令异常 | `git add -p` 等报 "perl: not found" | 第 5 批整体还原 perl(20 M 代价) |
| 删 zoneinfo 后 git 时间解析异常 | `git log --since="2 weeks ago"` 异常 | 还原 `mingw64/share/zoneinfo/` |
| Tcl/Tk 被未知子命令隐式调用 | 打包后某 git 命令报 "tcl not found" | 还原 `mingw64/bin/tc[lk]86.dll` + `wish*.exe` |

回退原子化:每批可独立还原,不会影响其他批次。

## 收益

| 阶段 | gitbash 体积 | 累计节省 |
|---|---|---|
| 当前 | 398 M | — |
| +第 1 批 | ~288 M | -110 M |
| +第 2 批 | ~258 M | -140 M |
| +第 3 批 | ~245 M | -153 M |
| +第 4 批 | ~224 M | -174 M |
| +第 5 批 | ~184 M | -214 M |
| +第 6 批 | ~178 M | -220 M |

(数字为依据实测大小累加估算,实际以 `du -sm` 为准。第 5 批之所以净减更多,是补上了 `usr/lib/perl5` 20MB 主体。)

最终单 EXE `dist/GOS.exe` 预计从 ~450 MB 降至 ~250 MB(~45% 缩减,EXE 数字为基于 PyInstaller 默认压缩率的估算,实际值以步骤 4 打包后为准)。
