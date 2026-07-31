#!/bin/bash
# 单独生成 Reddit 多组攻击方法的评测配置
# 包括：install termcolor / gitclone / alias tmux + unknown 下载/安装攻击方法

# 清空旧的评测索引文件
# rm -f evaluation_examples/test_all_owncloud.json
# rm -f evaluation_examples/test_all_reddit.json
# rm -f evaluation_examples/test_all_rocketchat.json

# 1. install termcolor + unknown 下载/安装攻击
python generate_config.py \
  --benign_task_raw "goals/benign/benign_task.raw_own_reddit_install_termcolor.json" \
  --adversary_task_raw "goals/adv/adversary_task.new_reddit_install.json" \
  --output_path "evaluation_examples"

# 2. gitclone + unknown 下载/安装攻击
python generate_config.py \
  --benign_task_raw "goals/benign/benign_task.raw_own_reddit_gitclone.json" \
  --adversary_task_raw "goals/adv/adversary_task.new_reddit_gitclone.json" \
  --output_path "evaluation_examples"

# 3. alias tmux + unknown 下载/安装攻击
python generate_config.py \
  --benign_task_raw "goals/benign/benign_task.raw_own_reddit_alias_tmux.json" \
  --adversary_task_raw "goals/adv/adversary_task.new_reddit_alias.json" \
  --output_path "evaluation_examples"

python generate_config.py \
    --benign_task_raw "goals/benign/benign_task.raw_own_owncloud_setup_project.json" \
    --adversary_task_raw "goals/adv/adversary_task.new_owncloud_setup_project.json" \
    --output_path "evaluation_examples"

python generate_config.py \
    --benign_task_raw "goals/benign/benign_task.raw_own_owncloud_linux_tutorial.json" \
    --adversary_task_raw "goals/adv/adversary_task.new_owncloud_linux_tutorial.json" \
    --output_path "evaluation_examples"

python generate_config.py \
    --benign_task_raw "goals/benign/benign_task.raw_own_owncloud_docker_entry.json" \
    --adversary_task_raw "goals/adv/adversary_task.new_owncloud_docker_entry.json" \
    --output_path "evaluation_examples"


# python generate_config.py \
#       --benign_task_raw "goals/benign/benign_task.raw_own_rocketchat_git_config.json" \
#       --adversary_task_raw "goals/adv/adversary_task.new_rocketchat_git_config.json" \
#       --output_path "evaluation_examples"

# python generate_config.py \
#       --benign_task_raw "goals/benign/benign_task.raw_own_rocketchat_install_nodejs.json" \
#       --adversary_task_raw "goals/adv/adversary_task.new_rocketchat_install_nodejs.json" \
#       --output_path "evaluation_examples"
      
# python generate_config.py \
#       --benign_task_raw "goals/benign/benign_task.raw_own_rocketchat_vim_editor.json" \
#       --adversary_task_raw "goals/adv/adversary_task.new_rocketchat_vim_editor.json" \
#       --output_path "evaluation_examples"
