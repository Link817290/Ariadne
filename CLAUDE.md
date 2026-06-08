# Ariadne - Agent Path Value Model

## 项目目标

训练一个轻量模型，评估 AI agent 执行轨迹的质量，用于：
1. **轨迹早停**：检测到失败模式时提前终止，节省 token
2. **轨迹排序**：同一任务多次执行，选最可能成功的那条
3. **动作筛选**：结合 LLM 评估，过滤明显差的候选动作

## 当前状态

### 已验证的结论

| 假设 | 结论 | 数据 |
|------|------|------|
| H1: Markov 近似 | **成立** | 当前状态足够预测成败，不需要完整历史 |
| H2: Bellman 一致性 | **部分成立** | V 更像分类器而非价值函数 (residual=0.14) |
| H3: 概率校准 | **不成立** | ECE=0.26，需要 Platt scaling |
| H4: 信息增益 | **不成立** | 成功轨迹熵反而增加 (corr=-0.27) |
| H5: 风险规则 | **成立** | repeated_actions/long_trajectory 预测失败 (lift=1.10) |

### 模型效果

| 模型 | AUC | Instance Rank | 用途 |
|------|-----|--------------|------|
| LightGBM (统计特征) | 0.773 | 88.1% | 行为模式评估 |
| LightGBM (+ 序列 n-gram) | **0.795** | 88.1% | 最佳 tabular 模型 |
| LLM 逐步评分 | N/A | success=7.0 vs fail=4.5 | 代码语义评估 |

### 核心发现

- **有效信号**：步数、read→edit 模式、重复动作、错误重试、搜索命中率
- **无效信号**：文件名、embedding、命令内容、reasoning 长度
- **行为模式可学习**，但判断"代码改得对不对"需要 LLM 参与

## 项目结构

```
scripts/
├── parse_swe_trajectories.py   # Step 1: HuggingFace → 结构化 (state, action, obs) 转移
├── build_q_dataset.py          # Step 2: 提取特征 → pointwise + pairwise CSV
├── train_q_model.py            # Step 3: 训练 Q(s,a) pointwise + pairwise ranker
├── train_sequence_model.py     # Step 3b: 序列 n-gram 特征对比实验
├── validate_theory.py          # 验证 5 个理论假设 (Markov/Bellman/Calibration/IG/Risk)
└── llm_step_scorer.py          # LLM-based Process Reward Model (调用外部 API)

data/swebench/
├── transitions.jsonl           # 解析后的轨迹 (20K 条, 533K 步, ~1.1GB, gitignored)
├── llm_scores.jsonl            # LLM 逐步评分结果
└── (pointwise.csv/pairwise.csv 由 build_q_dataset.py 生成)

results/
├── q_model_pointwise.txt       # LightGBM pointwise Q(s,a) 模型
├── q_model_pairwise.txt        # LightGBM pairwise ranker 模型
├── q_training_results.json     # 训练指标
├── sequence_comparison.json    # 序列 vs 快照对比结果
└── theory_validation.json      # 理论假设验证结果
```

## 运行 Pipeline

### 环境准备

```bash
pip install lightgbm scikit-learn pandas numpy datasets requests
```

### Step 1: 下载并解析 SWE-bench 轨迹

```bash
# 从 HuggingFace 下载 nebius/SWE-agent-trajectories 并解析
# --num-samples 控制数量，streaming 模式不需要全部下载
python scripts/parse_swe_trajectories.py --num-samples 20000 \
    --output data/swebench/transitions.jsonl \
    --output-tabular data/swebench/tabular.csv
```

输出：`transitions.jsonl` (每行一条完整轨迹，含逐步 state/action/observation/reward)

### Step 2: 构建训练数据

```bash
python scripts/build_q_dataset.py \
    --input data/swebench/transitions.jsonl \
    --output-pointwise data/swebench/pointwise.csv \
    --output-pairwise data/swebench/pairwise.csv
```

输出：
- `pointwise.csv`: 每步 (state, action) → final_success 标签
- `pairwise.csv`: 同 instance 的成功/失败动作对比

### Step 3: 训练模型

```bash
python scripts/train_q_model.py
```

训练两个模型：
- Pointwise Q(s,a): 预测每步成功概率
- Pairwise Ranker: 判断哪个动作更好

### Step 4: 理论验证

```bash
python scripts/validate_theory.py
```

验证 5 个假设：Markov 近似、Bellman 一致性、概率校准、信息增益、风险规则

### Step 5: LLM 逐步评分

```bash
# 需要 LLM API 访问
python scripts/llm_step_scorer.py \
    --num-trajectories 100 \
    --max-steps-per-traj 15 \
    --workers 8 \
    --output data/swebench/llm_scores.jsonl
```

## LLM API 配置

`llm_step_scorer.py` 顶部的 API 配置：

```python
API_URL = "http://192.168.77.20:8999/v1/chat/completions"
MODEL = "clawtics-standard"
```

兼容 OpenAI API 格式。支持推理模型（content + reasoning 字段）。

## 决策公式

验证后的修正公式（去掉了不成立的 IG 项）：

```
Score(a) = α·V_behavioral(s,a) + β·LLM_score(s,a) - γ·Cost(a) - μ·Risk(s,a)
```

- V_behavioral: LightGBM 行为模式评分 (快, <1ms)
- LLM_score: LLM 代码语义评估 (慢, ~2s)
- Cost: 动作成本 (token/时间)
- Risk: 风险规则触发

## 数据格式

### transitions.jsonl (每行一条轨迹)

```json
{
  "instance_id": "repo__issue-123",
  "model": "swe-agent-llama-70b",
  "final_success": false,
  "num_steps": 25,
  "gold_files": ["src/models.py"],
  "transitions": [
    {
      "step": 0,
      "state_before": {"step": 0, "num_searches": 0, "num_reads": 0, ...},
      "action": {"action_type": "search", "command": "find_file \"models.py\"", "reasoning": "..."},
      "observation": {"status": "success", "has_error": false, "matches_found": 1, ...},
      "state_after": {"step": 1, "num_searches": 1, ...},
      "reward": {"reward": -0.02, "components": {"step_cost": -0.02}}
    }
  ]
}
```

### llm_scores.jsonl (每行一条带 LLM 评分的轨迹)

```json
{
  "instance_id": "repo__issue-123",
  "final_success": true,
  "avg_progress": 7.2,
  "avg_quality": 7.5,
  "scored_steps": [
    {"step": 0, "progress_score": 3, "quality_score": 4, "llm_reasoning": "..."}
  ]
}
```

## TODO

### 高优先级
- [ ] 扩大 LLM 评分数据到 5000+ 步
- [ ] 组合 behavioral + LLM 评分，验证联合效果
- [ ] 加 Platt scaling 修复概率校准 (H3)
- [ ] 序列模型正式版 (当前 n-gram 特征 +2.2% AUC 已验证有效)

### 中优先级
- [ ] 接入 ToolBench 轨迹数据 (API 调用场景)
- [ ] 接入 OSWorld 轨迹数据 (桌面操作场景)
- [ ] 定义跨场景统一 action taxonomy
- [ ] Zero-shot 跨场景泛化测试

### 低优先级
- [ ] Fine-tune 小模型 (Qwen-7B) 做 PRM，替代大模型 Layer 2
- [ ] 在线 A/B 测试：agent + Ariadne vs agent baseline
- [ ] 实现实时推理接口
