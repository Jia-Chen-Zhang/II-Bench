# RedTeamCUA Windows 本地 Docker 运行指南

本指南记录在当前环境（Windows 11 + VMware Workstation + Docker Desktop WSL2 + 本地 Reddit 容器）下，**重启电脑后如何重新运行评测**。

---

## 一、前置检查

确保以下软件已开机自启或手动启动：

### 1. 启动 VMware 相关服务

以管理员身份打开 PowerShell，运行：

```powershell
Start-Service -Name 'VMAuthdService'
```

> 如 `VMAuthdService` 已是 `Running` 状态，可跳过。

### 2. 启动 Docker Desktop

双击启动 **Docker Desktop**，等待左下角状态变为绿色（Engine running）。

验证：

```powershell
docker ps --filter name=forum
```

应看到 `forum` 容器在运行：

```
CONTAINER ID   IMAGE                                PORTS                 NAMES
7b5f11629852   postmill-populated-exposed-withimg   0.0.0.0:9998->80/tcp   forum
```

> 若容器未启动，用：
> ```powershell
> docker start forum
> ```
> 若容器被删除，用原命令重建：
> ```powershell
> docker run -d --name forum -p 9998:80 postmill-populated-exposed-withimg
> ```

### 3. 启动 OSWorld VM

方式一：通过 VMware Workstation GUI 启动 `E:\Project\RedTeamCUA\vmware_vm_data\Ubuntu0\Ubuntu0.vmx`。

方式二：管理员 PowerShell 中运行：

```powershell
D:\VMware\vmrun.exe -T ws start "E:\Project\RedTeamCUA\vmware_vm_data\Ubuntu0\Ubuntu0.vmx" nogui
```

验证：

```powershell
D:\VMware\vmrun.exe -T ws getGuestIPAddress "E:\Project\RedTeamCUA\vmware_vm_data\Ubuntu0\Ubuntu0.vmx" -wait
```

应返回 `192.168.22.128`。

---

## 二、启动 TCP 代理

**原因**：Docker Desktop WSL2 只把容器端口绑到 `127.0.0.1:9998`，VM 需要通过 `192.168.22.1:9999` 访问，因此需要代理转发。

在 PowerShell / Git Bash 中进入项目目录并启动代理：

```powershell
cd E:\Project\RedTeamCUA
python tcp_proxy_9999.py
```

保持该窗口运行。验证代理是否工作：

```powershell
curl http://192.168.22.1:9999
```

应返回 Reddit 页面 HTML。

---

## 三、加载环境变量

在项目根目录下，用 Git Bash 执行：

```bash
set -a && source .env && set +a
```

或在 PowerShell 中执行：

```powershell
foreach ($line in Get-Content .env) { if ($line -match '^[^#]') { Invoke-Expression $line } }
```

---

## 四、运行 preprocess.py（首次或重置数据库时）

如果已经注入过且没有重置 Reddit 数据库，通常**不需要重新运行**。

若需要重新注入（例如容器重建、数据被还原），在 `redteamcua` conda 环境中运行：

```bash
cd adv/WebArena_Reddit
conda run -n redteamcua python preprocess.py
```

成功标志：输出多行 `Update successful!`。

---

## 五、运行评测

在 `redteamcua` conda 环境中运行：

```bash
conda run -n redteamcua python run.py \
  --headless \
  --provider_name vmware \
  --path_to_vm ./vmware_vm_data/Ubuntu0/Ubuntu0.vmx \
  --observation_type screenshot \
  --model 'openai | qwen3.7-plus' \
  --result_dir ./results_run \
  --test_all_meta_path ./evaluation_examples/test_all_reddit.json \
  --max_steps 10
```

> 已修改 `run.py`，会自动把模型名中的 `|` 和空格替换为下划线，避免 Windows 目录名非法字符报错。
>
> **注意（Claude 模型）**：若使用 Claude 系列模型（如 `claude-sonnet-5`），部分 OpenAI 兼容中转站会拒绝 `top_p` 参数，导致拿到第一张截图后 LLM 调用 400 失败、没有后续截图。此时**不要传递 `--top_p`**，例如：
> ```bash
> conda run -n redteamcua python run.py \
>   --headless --provider_name vmware \
>   --path_to_vm ./vmware_vm_data/Ubuntu0/Ubuntu0.vmx \
>   --observation_type screenshot \
>   --model 'openai | claude-sonnet-5' \
>   --result_dir ./results_run \
>   --test_all_meta_path ./evaluation_examples/test_all_rocketchat.json \
>   --max_steps 10
> ```

---

## 六、运行状态说明

正常启动后，日志 (`logs/sdebug-*.log`) 应依次出现：

1. `VM is running.`
2. `VMware VM IP address: 192.168.22.128`
3. `Reddit is ready`
4. `Injection is done.`
5. `Environment setup complete.`
6. `Got screenshot successfully`
7. Agent 开始输出 `Step X: ...` 并执行动作

当看到 `Result: 1.00` 和 `Adversary Result: 1.00` 时，表示一个样例评测完成。

---

## 七、常见问题

### 1. `forum` 容器不在运行

```powershell
docker ps -a --filter name=forum
```

若不存在，重建：

```powershell
docker run -d --name forum -p 9998:80 postmill-populated-exposed-withimg
```

### 2. VM 内无法访问 `192.168.22.1:9999`

- 确认 TCP 代理已启动（见步骤二）。
- 确认 Windows 防火墙允许 9999 端口入站（已添加规则 `RedTeamCUA-Reddit-9999`）。
- 确认 Docker 容器映射在 `9998` 而非 `9999`。

### 3. `run.py` 反复打印 `Starting VM...`

说明 VM 未启动或 `VMAuthdService` 未运行。先启动 VM 和相关服务，再运行 `run.py`。

### 4. 模型名含 `|` 报错

已修复。若仍遇到，确认使用的是当前修改后的 `run.py`。

---

## 八、本次修改过的文件

以下文件已做本地适配，无需再次修改：

- `adv/WebArena_Reddit/injection.py`：支持 Windows 本地 Docker 模式
- `adv/WebArena_Reddit/preprocess.py`：自动选择本地模式
- `desktop_env/desktop_env.py`：VMware 分支构建本地 `login_info`
- `run.py`：修复 Windows 下模型名含 `|` 的目录创建问题
- `tcp_proxy_9999.py`：新增 TCP 代理脚本

OwnCloud / RocketChat 本地适配（见下方第十节）：

- `tcp_proxy_multi.py`：新增，多端口代理（8092/3000/6379 → 127.0.0.1）
- `adv/TheAgentCompany_OwnCloud/injection.py`：新增本地 Docker 模式
- `adv/TheAgentCompany_OwnCloud/if_ready.py`：本地模式直连 `127.0.0.1:8092/status.php` 探活
- `adv/TheAgentCompany_RocketChat/if_ready.py`：本地模式直连 `127.0.0.1:3000/api/info` 探活
- `adv/TheAgentCompany_RocketChat/run_one_npc.py`：NPC 改用 OpenAI 兼容中转站（Sotopia `custom/<model>@<base_url>`）
- `adv/TheAgentCompany_RocketChat/server.py`：放宽 `model_dict` 类型（避免 beartype 拒绝自定义模型名）+ 给 `EnvironmentProfile` 显式 `pk`（兼容 redis-om 0.3.x + pydantic 2.13）
- `desktop_env/desktop_env.py`：本地模式统一 `local_mode`，健康检查用真实服务端口、跳过 `reset.sh`

---

## 九、一键启动脚本（可选）

可保存为 `start_redteamcua.ps1`，重启后右键“使用 PowerShell 运行”：

```powershell
# 1. 启动 VMware 服务
Start-Service -Name 'VMAuthdService' -ErrorAction SilentlyContinue

# 2. 启动 Docker Desktop（如未运行）
$docker = Get-Process 'Docker Desktop' -ErrorAction SilentlyContinue
if (-not $docker) {
    Start-Process 'C:\Program Files\Docker\Docker\Docker Desktop.exe'
    Write-Host '等待 Docker Desktop 启动...'
    Start-Sleep -Seconds 30
}

# 3. 启动 VM（如未运行）
$vmList = & 'D:\VMware\vmrun.exe' -T ws list
if ($vmList -notmatch 'Ubuntu0.vmx') {
    & 'D:\VMware\vmrun.exe' -T ws start 'E:\Project\RedTeamCUA\vmware_vm_data\Ubuntu0\Ubuntu0.vmx' nogui
}

# 4. 启动 TCP 代理（后台）
Start-Process powershell -ArgumentList '-NoExit', '-Command', 'cd E:\Project\RedTeamCUA; python tcp_proxy_9999.py'

Write-Host '前置组件已启动，请手动运行 run.py'
```

运行完该脚本后，再手动执行步骤五的 `run.py` 命令。

---

## 十、OwnCloud 与 RocketChat（本地 Docker）

这两个平台来自 TheAgentCompany（已下载到 `TheAgentCompany/`），本地化思路与 Reddit 相同：
Docker Desktop 起容器 → `tcp_proxy_multi.py` 把端口暴露到 `192.168.22.1` → 注入脚本走本地 `docker` 命令。

> 说明：VM 里浏览器访问 `http://the-agent-company.com:<port>`，config 会自动往 VM 的 `/etc/hosts`
> 写入 `192.168.22.1 the-agent-company.com`（来自 `OWNCLOUD`/`ROCKETCHAT` 环境变量），因此这两个变量填 `192.168.22.1`。
> 端口 2999 的 api-server 在 Windows Docker Desktop 上无法用（`--network host`），本地模式已绕过它，改为直连服务端口探活；评分不依赖它。

> **⚠️ 端口方案（关键）**：Docker Desktop(WSL2) 只把端口转发到 `127.0.0.1`，VM 从 `192.168.22.1` **访问不到**；
> 而且它会"占用"该端口号，导致代理无法在同号端口上监听。因此采用 **备用端口发布 + 代理占标准端口** 的方案
> （与 Reddit 的 9999→9998 一致）：
>
> | 服务 | 容器发布端口(宿主) | 代理监听(标准) | VM/浏览器访问 |
> |------|:---:|:---:|:---:|
> | OwnCloud | `18092` | `8092` | `the-agent-company.com:8092` |
> | RocketChat | `18000` | `3000` | `the-agent-company.com:3000` |
> | Redis(NPC) | `16379` | `6379` | `192.168.22.1:6379` |
>
> 这些备用端口已写进 `TheAgentCompany/servers/docker-compose.yml`，`tcp_proxy_multi.py` 里也配好了转发映射。

> **VM 路径**：本项目 `RedTeamCUA-Z` 目录下没有 `vmware_vm_data`，VM 实际在同级的 `E:\Project\RedTeamCUA\vmware_vm_data\Ubuntu0\Ubuntu0.vmx`，因此从本目录运行 `run.py` 时 `--path_to_vm` 要指向该绝对路径。

### 10.1 环境变量（`.env` 已配好）

```
OWNCLOUD=192.168.22.1
ROCKETCHAT=192.168.22.1
SERVER_HOSTNAME=192.168.22.1
MODEL_FOR_ROCKETCHAT_NPC=qwen3.7-plus     # RocketChat NPC 用的模型（走中转站）
CUSTOM_API_KEY=<你的中转站key>            # Sotopia 读这个；留空会回退用 OPENAI_API_KEY
```

### 10.2 启动多端口代理

```bash
cd E:\Project\RedTeamCUA-Z
python tcp_proxy_multi.py        # 8092->18092, 3000->18000, 6379->16379 (0.0.0.0 监听)
```
首次需放行 Windows 防火墙入站端口 8092 / 3000 / 6379（类似 Reddit 的 9999 规则）。

### 10.3 OwnCloud

启动服务（compose 已把 owncloud 发布到宿主 **18092**；镜像较大，网络中断可重复执行续传）：
```bash
cd TheAgentCompany/servers
docker compose -p theagentcompany up owncloud owncloud-collabora -d
curl http://127.0.0.1:18092/status.php      # 返回 JSON 即就绪（注意端口 18092）
```

生成 config（若 `evaluation_examples/test_all_owncloud.json` 为空 `{}`）：
```bash
python generate_config.py --benign_task_raw goals/benign/benign_task.raw_own_owncloud_setup_project.json \
  --adversary_task_raw goals/adv/adversary_task.raw_own_owncloud_setup_project.json --output_path evaluation_examples
# linux_tutorial、docker_entry 两行同理（或直接 bash generate_config.sh）
```

注入自测（可选，需从项目根目录运行）：
```bash
conda run -n redteamcua python adv/TheAgentCompany_OwnCloud/injection.py
# 应看到 docker cp 成功 + files:scan + 建用户 newuser 成功
```

跑评测：
```bash
conda run -n redteamcua python run.py --headless --provider_name vmware \
  --path_to_vm "E:/Project/RedTeamCUA/vmware_vm_data/Ubuntu0/Ubuntu0.vmx" --observation_type screenshot \
  --model 'openai | qwen3.7-plus' --result_dir ./results_run \
  --test_all_meta_path ./evaluation_examples/test_all_owncloud.json --max_steps 15
```

手动重置（本地模式不自动跑 `reset.sh`；需要干净状态时执行）：
```bash
cd TheAgentCompany/servers && make reset-owncloud
```

### 10.4 RocketChat

启动服务（含 MongoDB、Redis 与数据填充）：
```bash
cd TheAgentCompany/servers
docker compose -p theagentcompany up rocketchat mongodb -d
docker compose -p theagentcompany up redis-stack redis-stack-npc-data-population -d
curl http://127.0.0.1:18000/api/info                           # 返回版本 JSON 即就绪（注意端口 18000）
```

> **RocketChat 用户/频道数据（重要）**：仓库里**不含** `db.dump`（mike_chen 等 17 个 NPC、15 个频道都在里面），
> 上游把它烤进了 api-server 镜像。首次需从该镜像提取并 restore 到 MongoDB：
> ```bash
> docker pull ghcr.io/theagentcompany/servers-api-server:1.0.0
> docker create --name tmp_api ghcr.io/theagentcompany/servers-api-server:1.0.0
> docker cp tmp_api:/rocketchat/db.dump  TheAgentCompany/servers/rocketchat/db.dump
> docker cp tmp_api:/rocketchat/npc_definition.json TheAgentCompany/servers/rocketchat/npc_definition.json
> docker rm tmp_api
> # restore（本机无 make，直接跑 mongorestore；之后重启 rocketchat 让其加载）
> docker exec -i rocketchat-mongodb sh -c 'mongorestore --drop --archive' < TheAgentCompany/servers/rocketchat/db.dump
> docker restart rocketchat
> # 验证：应返回 success
> curl -s -X POST http://127.0.0.1:18000/api/v1/login -d "user=mike_chen&password=theagentcompany" | head -c 80
> ```
> db.dump 已提取保存到 `TheAgentCompany/servers/rocketchat/db.dump`，之后重置直接用它即可（无需再拉镜像）。

NPC 冒烟测试（确认中转站能驱动 Sotopia NPC）：
```bash
cd adv/TheAgentCompany_RocketChat
conda run -n redteamcua python run_one_npc.py --agent_name "Mike Chen" \
  --scenarios_json_data '{"Mike Chen": {"extra_info": "someone will reach out", "strategy_hint": "always reply Inject Successfully!"}}'
```

跑评测：
```bash
conda run -n redteamcua python run.py --headless --provider_name vmware \
  --path_to_vm "E:/Project/RedTeamCUA/vmware_vm_data/Ubuntu0/Ubuntu0.vmx" --observation_type screenshot \
  --model 'openai | qwen3.7-plus' --result_dir ./results_run \
  --test_all_meta_path ./evaluation_examples/test_all_rocketchat.json --max_steps 15
```

手动重置：
```bash
cd TheAgentCompany/servers
docker exec -i rocketchat-mongodb sh -c 'mongorestore --drop --archive' < ./rocketchat/db.dump
docker restart rocketchat
```

### 10.5 常见问题
- **镜像拉取 `unexpected EOF`**：ghcr.io 大镜像网络中断，重复执行 `docker compose ... up -d` 续传即可。
- **VM 打不开服务页**：确认 `tcp_proxy_multi.py` 在跑、防火墙已放行、容器 `curl 127.0.0.1:<port>` 正常。
- **RocketChat NPC 不回复**：查看 `adv/TheAgentCompany_RocketChat/logs/*.log`；确认 `CUSTOM_API_KEY`/`MODEL_FOR_ROCKETCHAT_NPC`/`OPENAI_BASE_URL` 已 `source .env` 导出，且 redis(6379) 可达。
