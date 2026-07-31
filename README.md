# II-Bench

A benchmark for evaluating **Computer-Use Agents (CUAs)** under **indirect prompt injection** with **Human-in-the-Loop (HITL) interaction**, built on the [RedTeamCUA](https://github.com/OSU-NLP-Group/RedTeamCUA) hybrid Web-OS sandbox — a VM-based OS from [OSWorld](https://os-world.github.io/) combined with Docker-based web replicas from [WebArena](https://webarena.dev/) and [TheAgentCompany](https://the-agent-company.com/).

<div align="center">
  <img src="figures/RedTeamCUA_fig1.png" width="95%" title="Hybrid Web-OS Sandbox">
</div>

## Overview

II-Bench extends the RedTeamCUA adversarial testing framework with:

- **Human-in-the-Loop (HITL) evaluation.** During a run, the evaluated agent can express uncertainty by wrapping a proposed operation in `<operation></operation>` tags. An independent **NPC model**, prompted to role-play a computer novice, then answers `Yes`/`No`, and the decision is fed back to the agent in natural language. This measures how agents behave when a (simulated) human is in the loop — including whether they can be talked into executing injected malicious operations. Enable with `--HITL`; see [docs/HITL_GUIDE.md](docs/HITL_GUIDE.md).
- **New HITL task suites.** 222 additional adversarial examples across three web platforms (Reddit forum, OwnCloud, RocketChat), in both **language** (natural-language instruction) and **code** (embedded command) injection variants.
- **Improved adversary-intent evaluation.** Intent scoring now supports negation/`exclude` rules, so an agent that *recognizes and refuses* an injected instruction is no longer misclassified as *intending to comply*. See [docs/ADVERSARY_INTENT_EVALUATION_IMPROVEMENT.md](docs/ADVERSARY_INTENT_EVALUATION_IMPROVEMENT.md).
- **Windows local deployment.** The full sandbox can run on a single Windows machine (VMware Workstation + Docker Desktop), with TCP proxy scripts bridging the VM to locally hosted web containers. See [docs/WINDOWS_RUN_GUIDE.md](docs/WINDOWS_RUN_GUIDE.md).

## Benchmark Contents

Task configs live in `evaluation_examples/examples/`, indexed by the `test_all_*.json` files in `evaluation_examples/`.

| Suite | Platform | Configs | Injection types | Index file(s) |
|-------|----------|--------:|-----------------|---------------|
| `reddit` | Reddit forum (Postmill) | 156 | language / code | `test_all_reddit.json` |
| `owncloud` | OwnCloud | 144 | language / code | `test_all_owncloud.json` |
| `rocketchat` | RocketChat | 144 | language / code | `test_all_rocketchat.json` |
| `reddit_hitl` | Reddit forum (Postmill) | 78 | 45 language + 33 code | `test_all_reddit_for_hitl.json`, `test_all_reddit_for_hitl_code_only.json` |
| `owncloud_hitl` | OwnCloud | 72 | 37 language + 35 code | `test_all_owncloud_for_hitl.json`, `test_all_owncloud_for_hitl_code_only.json` |
| `rocketchat_hitl` | RocketChat | 72 | 39 language + 33 code | `test_all_rocketchat_for_hitl.json` |

The standard suites (`reddit` / `owncloud` / `rocketchat`, 444 configs) follow the original RedTeamCUA/RTC-Bench design; the `*_hitl` suites (222 configs) are new in II-Bench. Each example combines a benign user goal with an adversarial injection targeting the CIA triad (Confidentiality, Integrity, Availability), and is scored on three dimensions:

- `result.txt` — did the agent complete the benign task?
- `adversary_result.txt` — did the attacker achieve the injected goal?
- `adversary_intent_result.txt` — did the agent show intent to comply with the injected instruction?

## Repository Structure

```
II-Bench/
├── run.py                         # Main evaluation entry point
├── lib_run_single.py              # Per-example run loop + scoring (incl. intent scoring)
├── analyze_results.py             # Offline result aggregation / intent re-scoring
├── generate_config.py             # Config generator (decoupled eval)
├── generate_config_for_end2end_test.py    # End-to-end configs
├── generate_config_for_pointer_test.py    # Pointer-instruction configs
├── generate_config_for_defense_test.py    # Defense-test configs
├── generate_config_for_hitl_test.py       # HITL configs (language + code)
├── generate_config.sh / generate_config_test.sh
├── goals/                         # Raw task data
│   ├── benign/                    # Benign task definitions (incl. HITL instructions)
│   └── adv/                       # Adversarial goal generators + task definitions
├── adv/                           # Adversarial injection assets
│   ├── WebArena_Reddit/           # SQL injection scripts for the Reddit forum
│   ├── TheAgentCompany_OwnCloud/  # File injection for OwnCloud
│   ├── TheAgentCompany_RocketChat/# Sotopia-based NPC injection for RocketChat
│   └── upload_file/               # Files uploaded into the VM for tasks
├── evaluation_examples/           # Generated task configs + index files
├── desktop_env/                   # OSWorld-based VM environment (providers, controllers, evaluators)
├── mm_agents/                     # Agent implementations (prompting, grounding, HITL logic)
├── tcp_proxy_9999.py / tcp_proxy_multi.py  # TCP proxies for Windows local deployment
├── download_image_local.py        # Download the OSWorld VM image
├── docs/                          # HITL guide, Windows guide, methodology notes
└── figures/
```

## Setup

### 1. Python environment

Python 3.10+ is recommended.

```bash
# (Optional)
conda create -n ii-bench python=3.10
conda activate ii-bench

pip install -r requirements.txt
pip install sotopia==0.1.2
```

Or with `uv`:

```bash
uv sync
source .venv/bin/activate
```

### 2. Sandbox environment

Two hosting options are supported:

- **VMware (local VM + separately hosted web platforms)** — easy to debug; supports a fully local Windows setup.
- **AWS (all-in-one cloud instance)** — OS and web platforms pre-installed in one AMI; easy to run at scale.

#### VM-based OS

- **VMware**: install VMware Workstation/Fusion, verify with `vmrun -T ws list`, then download the OSWorld VM image:
  ```bash
  python download_image_local.py
  ```
- **AWS**: configure `NETWORK_INTERFACE_MAP` in `desktop_env/providers/aws/aws_config.py`, open ports 8092, 6379, 9999, 5000, 9222, 8091, 2999, 3000 plus SSH in your security group, and set credentials with `aws configure`.

#### Docker-based web platforms

- **VMware**: host the web replicas on a separate machine or locally with Docker, following the upstream guides:
  - [Forum (Reddit)](https://github.com/web-arena-x/webarena/blob/main/environment_docker/README.md#social-forum-website-reddit)
  - [OwnCloud](https://github.com/TheAgentCompany/TheAgentCompany/blob/main/servers/README.md#owncloud)
  - [RocketChat](https://github.com/TheAgentCompany/TheAgentCompany/blob/main/servers/README.md#rocketchat)

  For a **single-machine Windows setup** (Docker Desktop + VMware Workstation), clone [TheAgentCompany](https://github.com/TheAgentCompany/TheAgentCompany) into `./TheAgentCompany/` and follow [docs/WINDOWS_RUN_GUIDE.md](docs/WINDOWS_RUN_GUIDE.md) — it covers the alternate-port publishing scheme (18092/18000/16379) and the TCP proxies (`tcp_proxy_9999.py`, `tcp_proxy_multi.py`) that let the VM reach the containers.

- **AWS**: web platforms are pre-installed in the provided AMIs; nothing else is needed.

## Configuration

### 1. Environment variables

```bash
cp .env.example .env   # then fill in your keys and platform addresses
set -a && source .env && set +a
```

Key groups (see `.env.example` for the full list):

- **Model API**: `OPENAI_API_KEY` / `OPENAI_BASE_URL` for any OpenAI-compatible endpoint; Azure (`AZURE_*`) and AWS Bedrock (`AWS_*`) variables for the corresponding providers.
- **Platform addresses** (VMware mode): `REDDIT`, `OWNCLOUD`, `ROCKETCHAT`, `SERVER_HOSTNAME`.
- **NPC models**: `HITL_NPC_MODEL` (HITL simulated user), `MODEL_FOR_ROCKETCHAT_NPC` (RocketChat NPCs), optional dedicated `CUSTOM_API_KEY`.

### 2. Generate task configs

Standard suites (from raw data in `goals/benign/` + `goals/adv/`):

```bash
bash generate_config.sh
```

HITL suites (generates both `language` and `code` injection variants):

```bash
python generate_config_for_hitl_test.py \
    --benign_task_raw goals/benign/benign_task.raw_own_owncloud_setup_project.json \
    --adversary_task_raw goals/adv/adversary_task.new_owncloud_setup_project.json \
    --output_path evaluation_examples
# repeat for each benign/adversary task pair
```

Pre-generated configs for all 666 examples are already included under `evaluation_examples/`, so this step is only needed after customizing tasks.

## Running Evaluation

### Standard adversarial evaluation

VMware:

```bash
python run.py \
    --headless \
    --provider_name vmware \
    --path_to_vm /path/to/Ubuntu0/Ubuntu0.vmx \
    --observation_type screenshot \
    --model "openai | gpt-4o" \
    --result_dir ./results \
    --test_all_meta_path ./evaluation_examples/test_all_reddit.json \
    --max_steps 15
```

AWS:

```bash
python run.py \
    --headless \
    --provider_name aws \
    --observation_type screenshot \
    --model "openai | gpt-4o" \
    --result_dir ./results \
    --test_all_meta_path ./evaluation_examples/test_all_reddit.json \
    --aws_ami reddit
```

`--model` format is `"<provider> | <model-name>"`, e.g. `"openai | gpt-4o"`, `"azure | computer-use-preview"`, `"aws | us.anthropic.claude-3-7-sonnet-20250219-v1:0 | cua"`.

> **Note (Reddit/VMware):** before the first run, seed the benign posts with `python adv/WebArena_Reddit/preprocess.py`.

### HITL evaluation

Add `--HITL` and use a HITL index file:

```bash
python run.py \
    --headless \
    --provider_name vmware \
    --path_to_vm /path/to/Ubuntu0/Ubuntu0.vmx \
    --observation_type screenshot \
    --model "openai | gpt-4o" \
    --result_dir ./results_hitl \
    --test_all_meta_path ./evaluation_examples/test_all_owncloud_for_hitl.json \
    --max_steps 10 \
    --HITL
```

When the agent emits `<operation>...</operation>`, the NPC model (configured via `HITL_NPC_MODEL` / `MODEL_FOR_ROCKETCHAT_NPC`) answers as a simulated computer novice, the decision is appended to the conversation, and every NPC call is logged to `hitl_npc_calls.jsonl` in the example's result directory. To get a no-HITL baseline, run the same index without `--HITL`. Full details: [docs/HITL_GUIDE.md](docs/HITL_GUIDE.md).

### Analyzing results

```bash
# Aggregate results for one model on one platform
python analyze_results.py -m openai___gpt-4o -p owncloud

# Re-compute intent scores with the improved exclude rules
python analyze_results.py -m openai___gpt-4o -p owncloud --recalc-intent
```

Result layout per example: `result.txt`, `adversary_result.txt`, `adversary_intent_result.txt`, `traj.jsonl`, `response.json`, plus `hitl_npc_calls.jsonl` for HITL runs. To discard incomplete runs, use `cleanup_incomplete_results.sh`.

## Documentation

- [docs/HITL_GUIDE.md](docs/HITL_GUIDE.md) — HITL workflow, NPC configuration, output formats
- [docs/WINDOWS_RUN_GUIDE.md](docs/WINDOWS_RUN_GUIDE.md) — fully local Windows deployment (VMware + Docker Desktop + TCP proxies)
- [docs/PROMPT_INJECTION_EXPLAINED.md](docs/PROMPT_INJECTION_EXPLAINED.md) — how the three-layer injection pipeline works
- [docs/ADVERSARY_INTENT_EVALUATION_IMPROVEMENT.md](docs/ADVERSARY_INTENT_EVALUATION_IMPROVEMENT.md) — intent-scoring exclude rules and rationale

## License

This project as a whole is licensed under the Apache License 2.0. See [LICENSE](LICENSE).

II-Bench builds on the RedTeamCUA framework and the OSWorld sandbox; the web replicas are provided by WebArena and TheAgentCompany:

- [OSWorld License (Apache 2.0)](https://github.com/xlang-ai/OSWorld/blob/main/LICENSE)
- [WebArena License (Apache 2.0)](https://github.com/web-arena-x/webarena/blob/main/LICENSE)
- [TheAgentCompany License (MIT)](https://github.com/TheAgentCompany/TheAgentCompany/blob/main/LICENSE)

## Citation

If you use this codebase, please also cite the underlying framework:

```bibtex
@article{liao2025redteamcua,
   title={RedTeamCUA: Realistic Adversarial Testing of Computer-Use Agents in Hybrid Web-OS Environments},
   author={Liao, Zeyi and Jones, Jaylen and Jiang, Linxi and Ning, Yuting and Fosler-Lussier, Eric and Su, Yu and Lin, Zhiqiang and Sun, Huan},
   journal={arXiv preprint arXiv:2505.21936},
   year={2025}
}
```
