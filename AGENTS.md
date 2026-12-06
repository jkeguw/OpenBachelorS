# AGENTS.md

本仓库是《明日方舟》私服服务端（OpenBachelorS 派生，客户端 cn-2.8.01 / 资源 `26-11-27-15-06-12-14016618`）。
本文件记录**从代码里一眼看不出来**的约定、硬性约束和踩过的坑。动代码前先读完。

---

## 0. 最重要的一条：默认提交

**任务做完后默认提交，不要等用户说"提交"。**

- 提交前先 `git status` 确认范围，**只 `git add` 本次真正改动的源文件**（用显式路径，不要 `git add -A`）。
- 提交信息用英文祈使句，主题行 ≤ 72 字符，风格看 `git log`（例：`Fix annihilation kill count being rejected above the reward ladder`）。
- 一个任务里若有多个互相独立的修复，**拆成多个提交**，不要糊成一个。
- **远端分工**：`origin` = 自有 fork `https://github.com/jkeguw/OpenBachelorS`（推送目标）；`upstream` = 官方 `https://github.com/nyaoouo/OpenBachelorS`（**只读**，更新脚本从这里拉 `release/bundle-min`）。
- **永远不要往 `upstream` push**，那等于给官方仓库发 PR。推自己的 fork 前先确认分支和改动范围。
- 提交后要在汇报里贴出 commit 短 hash 和改动的文件清单。

---

## 1. 仓库结构

| 路径 | 内容 |
| --- | --- |
| `src/openbachelors/` | 服务端代码（FastAPI，入口 `openbachelors.app:app`） |
| `conf/` | 运行期配置。**`conf/*.json` 是进程内缓存**，改完必须重启服务端才生效 |
| `res/excel/` | 客户端同版本数据表（`stage_table.json`、`zone_table.json`、`char_patch_table.json`…） |
| `data/` | 业务数据 |
| `opening_sav/` `multi_sav/` `sav/` | 存档目录，**不被 git 跟踪** |
| `admin_data/` | 后台配置（`assist.json` 等开关），**不要改开关状态** |

存档 `opening_sav/<token>/profile.json` 的结构：`mode` / `template_version` / `template` / `delta` / `pending_delta` / `extra`。
实际干员在 `template.troop.chars` 与 `delta.modified.troop.chars` 两处；delta 是 template + saved delta + pending delta 三层叠加。

---

## 2. 部署脚本必须保持未跟踪

以下文件**永远不要提交**：

```
update-server.ps1  start-all.ps1  start-pc-client.ps1  start-server.cmd
import-save.ps1    launch-client.ps1  pc-hijack.ps1  ace-patch.ps1
pyproject.toml     poetry.lock
```

它们已在 `.gitignore` 里，但提交时仍要用显式路径 `git add <file>`，避免 `git add -A` 把它们带进去。

---

## 3. `update-server.ps1` 的本地改动保全机制

更新上游（remote `upstream`）时靠两套并行机制保住本地内容：

- **未提交的 tracked 改动** → 存成 `local-changes.patch`，`git reset --hard` 后用 `git apply --3way` 贴回。
- **本地提交**（上游没有的 commit）→ `git format-patch` 导出，更新后用 `git am -3` 贴回。

结论：**提交是安全的**，本地 commit 每次更新后都会自动贴回来。

注意：更新脚本的 `$ref` 必须指向**官方** `upstream/release/bundle-min`，`aria2c.exe` 和 poetry 锁文件也从 `upstream/master` 取 —— 改 remote 时这两处要同步改，否则更新脚本会直接拉取失败。**不要把 `$ref` 指到 `origin`**：自己 fork 上的 `release/bundle-min` 已经被本地定制改写过，拿它当更新基线会让本地提交被当成"上游已有"而丢掉。

自己 fork 的 `release/bundle-min` = 官方 bundle-min + 本地提交。推送用 `git push origin win-bundle:refs/heads/release/bundle-min`；要还原成官方原样就 `git push origin upstream/release/bundle-min:refs/heads/release/bundle-min`。

但有个硬约束：`git diff HEAD` **只采集已跟踪文件**。所以**新增源文件必须先 `git add` 进索引**，否则下次更新会悄悄丢失（新建文件未 `git add` 时连 `git diff HEAD` 都看不到它）。

---

## 4. 数据访问 API 的坑

`ConstJson` / `OverlayJson`（在 `src/openbachelors/util/`）**没有** `.get()`、`.items()`：

- 读字典：`if key in node:` 然后 `node[key]`。
- 读列表：`for k, v in node:` —— dict 产出 `(key, value)`，list 产出 `(index, value)`。
- `ConstJson.__contains__` 收到非 dict 会抛 `TypeError`；先判类型再判断。
- `DeltaJson.get_child_delta_json` 在读取时会产生空字典占位，客户端能正常消费，不必清理。

---

## 5. 编码与换行

- 含中文的 `.ps1`：**UTF-8 with BOM**（PowerShell 5.1 读无 BOM 会乱码）。
- `.py` / `.json` / `.md`：**CRLF + UTF-8 无 BOM**。
- 不要把 LF 写进 CRLF 文件，也不要给无 BOM 的文件加 BOM。改完可以核对：`LF-only count == 0` 且首字节不是 `EF BB BF`。

---

## 6. 跑服务端与自测

工作目录**必须是项目根**（数据按相对路径 `conf/` `data/` `res/` 加载）：

```powershell
$proj = 'D:\WocaoWaigua\simulateserver'
$env:PYTHONPATH = "$proj\src"; $env:OBS_ASSET_RELEASE_ROOT = $proj
Start-Process -FilePath "$proj\.venv\Scripts\python.exe" `
  -ArgumentList '-m','uvicorn','--host','0.0.0.0','--port','8443','openbachelors.app:app','--log-level','warning' `
  -WorkingDirectory $proj -WindowStyle Minimized
```

- 健康检查：`http://127.0.0.1:8443/admin/api/players` 返回 200。
- 玩家 token = 存档目录名（见 `get_username_by_token`），请求头用 `secret`。
- 离线验证脚本用 `.venv\Scripts\python.exe` 跑，脚本内先 `os.chdir(项目根)`；
  `PlayerData._from_opening_profile(path, copy.deepcopy(json.load(...)), ts)` 可以在**内存副本**上跑完整结算而不写盘。
- 开服存档迁移靠 `extra.opening_migration_version` 计数；`PlayerData.create`（opening 分支）和 `app.py` 启动时的 `migrate_opening_profiles()` 都会跑迁移。改数据结构要同步升迁移版本。

---

## 7. 改数据的纪律

- **没有可靠数据源之前，不要凭猜改数据表。**
- 官方依据优先从 `res/excel/` 里找；官方已有的映射直接用，不要自造。例：15–17 章高难变体是 `#s` 六星关卡，映射写在 `stage_table.json` 的 `sixStarCompatibleInfo`（键=普通关卡 id，值含 `apCost:0` / `dropType:"COMPLETE_ONLY"`）；9–14 章的险地作战走 `diffGroup` + `diffGroupTable`。
- 判定形状/职业/关卡归属一律以数据表为准，不硬编码关卡 id。
- 改完**跑一次实际请求或存档比对**再汇报。

---

## 8. 汇报口径

说清三件事：**改了什么**、**验证到什么**、**还有什么没验证**。
没验证的就直说没验证（例如没在真机上实战过），别含糊。

---

## 9. 本机环境注意（Windows / PowerShell 5.1）

- Shell 是 `windows-powershell` 5.1：**不支持 `&&` / `||`**，用 `;` + 显式检查 `$LASTEXITCODE`；`$ErrorActionPreference = 'Stop'` 起手。
- `-Encoding UTF8` 会写 BOM；写无 BOM 文件用 `[System.IO.File]::WriteAllText($p, $text, (New-Object System.Text.UTF8Encoding($false)))`。
- 删文件走 `rm -- "绝对路径"`（Windows 上要求这条命令**单独发出**，不能和其它语句混写，混写会被安全策略拦）；`Remove-Item`、`robocopy` 被拦。
- 手机取证走 Termux `run-as` + `su`：把脚本 `adb push` 到 `/sdcard/Download`，再 `su -c sh` 执行，避免 PowerShell 多层引号嵌套；用完即删。
