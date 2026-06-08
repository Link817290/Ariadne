# Ariadne - Agent Trajectory Quality Evaluation System

## 目标

自动评估 AI agent 执行轨迹的质量，用于：
1. **筛选 SFT 训练数据** — 高分轨迹留用，低分轨迹丢弃
2. **Best-of-N 轨迹选择** — 同任务多轨迹中选最优
3. **诊断失败模式** — 定位 agent 在哪一步出了问题
4. **闭环验证** — 证明筛选后的数据确实提升 SFT 效果

## 架构

```
输入: agent 执行轨迹 (任意场景)
  │
  ├─ Layer 1: ORM (Outcome Reward Model)     ← 快, <1ms/轨迹
  │   LightGBM 行为模式分类器
  │   输出: P(success) ∈ [0,1], Platt scaling 校准
  │
  ├─ Layer 2: PRM (Process Reward Model)     ← 慢, ~2s/步
  │   LLM 逐步评分 (progress + quality)
  │   输出: 每步 0-10 分
  │
  ├─ Layer 3: Noise Correction (CORES²)     ← 离线
  │   修正 final_success 标签噪声
  │   输出: corrected soft labels
  │
  └─ Output: 综合评分 + 诊断标签 + 数据筛选建议
```

## 理论基础

| 组件 | 数学公式 | 论文依据 |
|------|---------|---------|
| ORM | $P(Y=1 \mid \text{trajectory})$ | SWE-RM (ICML 2025) |
| PRM | $\forall t: \text{score}_t = \text{PRM}(s_0..s_t)$ | OpenAI "Let's Verify Step by Step" (2023) |
| 步级奖励 | $r_t = V(s_{t+1}) - V(s_t)$ (advantage) | AgentPRM (2025) |
| 噪声修正 | $P(\tilde{y} \mid y) = T$ (transition matrix) | CORES² (ICLR 2021, Zhaowei Zhu) |
| 数据筛选 | Best-of-N: $y^* = \arg\max RM(x,y)$ | 标准 RLHF pipeline |

### 已验证的假设 (基于 5000 条 SWE-bench 轨迹)

| 假设 | 结论 | 数据 |
|------|------|------|
| Markov 近似 | ✅ 成立 | 当前特征够用，不需要完整历史 |
| Bellman 一致性 | ⚠️ 部分成立 | V 更像分类器 (residual=0.14) |
| 概率校准 | ❌ → 已修复 | 加了 Platt scaling |
| 信息增益 | ❌ 不成立 | 已从公式中移除 |
| 风险规则 | ✅ 成立 | lift=1.10 |
| 序列特征 | ✅ 有用 | +2.2% AUC |
| LLM 评分 | ✅ 显著 | success=7.0 vs fail=4.5 |

## 项目结构

```
src/
├── data_loader.py          # 数据加载: HuggingFace → 结构化轨迹
├── orm.py                  # Layer 1: ORM 轨迹级评分 (LightGBM + Platt)
├── prm.py                  # Layer 2: PRM 步级评分 (LLM API)
├── noise_correction.py     # Layer 3: CORES²噪声修正 (soft label + sieve)
├── scorer.py               # 统一评分接口 (组合 ORM + PRM + 诊断)
└── universal_features.py   # 跨场景通用特征 (场景无关 action taxonomy)

scripts/
└── run_pipeline.py         # 主 pipeline: 下载 → 训练 → 评分 → 评估
```

## 运行

### 环境

```bash
pip install lightgbm scikit-learn pandas numpy datasets requests
```

### 完整 pipeline

```bash
# 下载 5000 条 SWE-agent 轨迹 + 训练 ORM + 噪声修正
python scripts/run_pipeline.py --num-samples 5000 --skip-prm

# 带 PRM (需要 LLM API)
python scripts/run_pipeline.py --num-samples 5000 --prm-samples 50 --prm-workers 8
```

### 只跑 ORM (不需要 LLM)

```bash
python scripts/run_pipeline.py --skip-download --skip-prm
```

## LLM API 配置

`src/prm.py` 中修改：

```python
DEFAULT_API_URL = "http://192.168.77.20:8999/v1/chat/completions"
DEFAULT_MODEL = "clawtics-standard"
```

兼容 OpenAI API 格式，支持推理模型 (content + reasoning 字段)。

## 跨场景泛化

`src/universal_features.py` 定义了场景无关的 action taxonomy：

| 通用类别 | SWE-agent | WebArena | ToolBench | OSWorld |
|---------|-----------|----------|-----------|---------|
| GATHER | search, read_file | read_text | read_response | open_file |
| MODIFY | edit_file, write_file | type, fill_form | format_output | type_text |
| VERIFY | validate | check | validate_result | verify_content |
| NAVIGATE | (scroll, goto) | click, go_back | - | click, drag |
| REASON | think | - | think, plan | - |
| EXECUTE | run_command, finish | submit_form | api_call | run_program |

通用行为模式特征（不依赖具体工具命令）：
- `gather_before_modify`: 先收集信息再修改 (好模式)
- `modify_then_verify`: 修改后验证 (好模式)
- `error_retry`: 出错后盲目重试 (坏模式)
- `action_diversity`: 动作多样性
- `gather_early_ratio`: 早期信息收集比例

### 泛化验证方式

```
1. 在 SWE-bench (code) 上训 ORM
2. 在 ToolBench (API) / WebArena (web) 上 zero-shot 测试
3. 如果通用特征有效 → 行为模式跨场景泛化
4. 混合多场景数据训练 → 对比单场景
```

### 数据源

| 数据集 | 场景 | 轨迹数 | HuggingFace ID |
|--------|------|--------|----------------|
| SWE-agent | code | 80K | `nebius/SWE-agent-trajectories` |
| ToolBench | API | 16K | `tuandunghcmut/toolbench-v1` |
| OSWorld | desktop | 369 | `xlangai/ubuntu_osworld_verified_trajs` |
| WebArena | browser | 179 | `AmineHA/WebArena-Verified` |

## 数据格式

### 输入: 解析后的轨迹 (parsed.jsonl)

```json
{
  "instance_id": "repo__issue-123",
  "model": "swe-agent-llama-70b",
  "final_success": false,
  "num_steps": 25,
  "problem_text": "issue description...",
  "gold_files": ["src/models.py"],
  "steps": [
    {
      "action_type": "search",
      "command": "find_file \"models.py\"",
      "reasoning": "Need to find the relevant file",
      "observation": {"has_error": false, "summary": "Found 1 match", "length": 144, "matches": 1}
    }
  ]
}
```

### 输出: 评分结果

```json
{
  "instance_id": "repo__issue-123",
  "orm_score": 0.72,
  "prm_progress": 6.5,
  "prm_quality": 7.0,
  "combined_score": 0.68,
  "diagnosis": ["EDIT_BEFORE_READ", "HIGH_ERROR_RATE"]
}
```

## 相关工作

| 论文 | 年份 | 关系 |
|------|------|------|
| [SWE-RM](https://arxiv.org/abs/2512.21919) | ICML 2025 | 最接近竞品：30B reward model for SWE agents |
| [Let's Verify Step by Step](https://arxiv.org/abs/2305.20050) | 2023 | PRM 理论基础 |
| [AgentPRM](https://arxiv.org/abs/2511.08325) | 2025 | Agent 专用 PRM |
| [CORES²](https://arxiv.org/abs/2010.02347) | ICLR 2021 | 噪声标签修正方法 |
| [WebSTAR](https://arxiv.org/pdf/2512.10962) | 2025 | Web agent 步级过滤 |
| [ToolRM](https://arxiv.org/abs/2510.26167) | 2025 | 工具调用 reward model |
| [LIMA](https://arxiv.org/abs/2305.11206) | 2023 | 数据质量 > 数量 |

## TODO

### 高优先级
- [ ] 在服务器上跑完整 pipeline (20K 轨迹 + PRM)
- [ ] Best-of-N 评估: 用 ORM 分数选轨迹，对比随机选的成功率
- [ ] 接入 ToolBench 数据，验证通用特征跨场景泛化

### 中优先级
- [ ] SFT 闭环验证: filtered data SFT vs all data SFT vs random data SFT
- [ ] 噪声修正效果验证: corrected labels 训的 ORM 是否更好
- [ ] PRM 数据扩到 5000+ 步

### 低优先级
- [ ] Fine-tune 小模型做 PRM (替代大模型, 降低成本)
- [ ] 接入 WebArena / OSWorld 数据
- [ ] 在线评估: 实时给运行中的 agent 打分
