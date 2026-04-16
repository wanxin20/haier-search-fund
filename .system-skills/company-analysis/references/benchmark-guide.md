# 行业对标分析指南

本指南定义公司全面分析中的行业对标方法、数据获取渠道、计算口径、对标维度。

## 一、对标对象类型

### 1.1 三类标准对标对象

| 对标类型 | 英文标识 | 说明 | 数据来源 |
|---------|---------|------|---------|
| 赛道均值 | `track_average` | 所属赛道（L3 细分行业）全量企业的平均水平 | 鲸准 / 艾瑞 / 易观 / 同花顺行业分类 |
| 赛道 TOP3 | `track_top3` | 所属赛道内市占率/营收 TOP3 企业 | 鲸准 / 东财 / Wind |
| 同轮次企业 | `same_round` | 同一融资轮次（天使/A/B/C/D/Pre-IPO）的企业 | 鲸准 / 企查查融资数据 |
| 自定义 | `custom` | 用户手动指定对标企业列表 | 用户输入 |

### 1.2 选择建议

| 项目状态 | 推荐对标类型 | 理由 |
|---------|-------------|------|
| 储备 | 赛道均值 + 赛道 TOP3 | 判断赛道天花板和当前标的位置 |
| 投前（默认）| 赛道 TOP3 + 同轮次 | 对标标杆评估成长空间，同轮次判断估值合理性 |
| 投后 | 赛道 TOP3 | 跟踪标的是否向头部靠近 |
| 退出 | 同轮次 + 赛道 TOP3 | 判断退出估值合理性 |

---

## 二、对标维度

### 2.1 财务维度（默认启用）

| 指标 | 单位 | 计算口径 | 对标意义 |
|------|------|---------|---------|
| 营业收入 | 万元 | 最新年度营收 | 规模对标 |
| 营收增速 | % | (当年-上年)/上年 × 100% | 成长速度对标 |
| 归母净利润 | 万元 | 归属母公司股东净利润 | 盈利规模对标 |
| 净利润增速 | % | 同上 | 盈利成长对标 |
| 毛利率 | % | (营收-营业成本)/营收 × 100% | 盈利质量对标 |
| 净利率 | % | 净利润/营收 × 100% | 净盈利能力对标 |
| 资产负债率 | % | 总负债/总资产 × 100% | 财务杠杆对标 |
| 研发投入占比 | % | 研发投入/营收 × 100% | 创新投入对标 |
| 经营现金流净额 | 万元 | 经营活动产生的现金流量净额 | 现金流健康对标 |

### 2.2 专利维度

| 指标 | 单位 | 计算口径 |
|------|------|---------|
| 专利申请总量 | 件 | 累计申请量 |
| 授权总量 | 件 | 累计授权量 |
| 发明专利占比 | % | 发明专利数/授权总量 × 100% |
| 核心专利数量 | 件 | 用户标注 + AI 识别（保护范围广、被引频次高）|
| 授权率 | % | 授权量/申请量 × 100% |
| 近 1 年申请增速 | % | 当年申请量/上年 × 100% - 100% |

### 2.3 人力维度

| 指标 | 单位 | 计算口径 |
|------|------|---------|
| 员工总人数 | 人 | 最新期末 |
| 研发人员占比 | % | 研发/总人数 × 100% |
| 人均营收 | 万元 | 营收/员工数 |
| 人均创利 | 万元 | 净利润/员工数 |
| 员工流失率 | % | 年流失人数/平均人数 × 100% |
| 股权激励覆盖率 | % | 激励人数/总人数 × 100% |

### 2.4 市场维度

| 指标 | 单位 | 计算口径 |
|------|------|---------|
| 赛道市占率 | % | 公司营收/赛道总规模 × 100% |
| 行业排名 | 名次 | 按营收或市占率 |
| 客户集中度 | % | 前 3/前 5 大客户营收占比 |
| 营收区域分布 | % | 各省/大区营收占比 |

---

## 三、对标计算方法

### 3.1 赛道均值计算

```python
def calculate_track_average(track_id: str, metric: str, year: int) -> float:
    """
    赛道均值 = 该赛道所有企业该指标的算术平均
    排除：① 停业/注销企业 ② 指标异常值（3σ 外）③ 数据缺失企业
    """
    companies = get_companies_in_track(track_id, active=True, year=year)
    values = [c.get(metric) for c in companies if c.get(metric) is not None]
    values = remove_outliers(values, n_std=3)
    return sum(values) / len(values) if values else None
```

### 3.2 TOP3 均值计算

```python
def calculate_top3_average(track_id: str, metric: str, year: int, rank_by: str = "revenue") -> float:
    """
    TOP3 均值 = 按 rank_by 指标（默认营收）排序取前 3 家的该指标算术平均
    """
    companies = get_companies_in_track(track_id, active=True, year=year)
    companies.sort(key=lambda c: c.get(rank_by, 0), reverse=True)
    top3 = companies[:3]
    values = [c.get(metric) for c in top3 if c.get(metric) is not None]
    return sum(values) / len(values) if values else None
```

### 3.3 同轮次均值计算

```python
def calculate_same_round_average(round_type: str, metric: str, year: int) -> float:
    """
    同轮次均值 = 同一轮次（如 B 轮）的所有已披露公司该指标均值
    时间窗口：近 2 年内完成该轮次的公司
    """
    companies = get_companies_by_funding_round(round_type, year_window=2)
    values = [c.get(metric) for c in companies if c.get(metric) is not None]
    values = remove_outliers(values, n_std=3)
    return sum(values) / len(values) if values else None
```

---

## 四、定位评估规则

### 4.1 单指标定位

对比公司值与对标值，按阈值自动判定：

| 公司值 / 对标值 | 定位标签 | 颜色 |
|----------------|---------|------|
| ≥ 150% | 显著领先 | 🟢 |
| 110% - 150% | 领先 | 🟢 |
| 90% - 110% | 平均水平 | 🟡 |
| 60% - 90% | 落后 | 🟠 |
| < 60% | 显著落后 | 🔴 |

### 4.2 综合定位评分

```python
def overall_position_score(company_metrics: dict, benchmark_metrics: dict, weights: dict) -> dict:
    """
    综合定位评分 = Σ(单指标定位分 × 权重)
    定位分：显著领先=5 / 领先=4 / 平均=3 / 落后=2 / 显著落后=1
    """
    score = 0
    breakdown = {}
    for metric, weight in weights.items():
        company_val = company_metrics.get(metric)
        benchmark_val = benchmark_metrics.get(metric)
        if company_val is None or benchmark_val is None or benchmark_val == 0:
            continue
        ratio = company_val / benchmark_val
        point = 5 if ratio >= 1.5 else 4 if ratio >= 1.1 else 3 if ratio >= 0.9 else 2 if ratio >= 0.6 else 1
        breakdown[metric] = {"value": company_val, "benchmark": benchmark_val, "ratio": ratio, "point": point}
        score += point * weight
    return {"score": score, "breakdown": breakdown}
```

### 4.3 默认权重

| 维度 | 默认权重 |
|------|---------|
| 营收增速 | 20% |
| 毛利率 | 15% |
| 净利率 | 10% |
| 研发投入占比 | 15% |
| 专利发明占比 | 10% |
| 市占率 | 15% |
| 人均营收 | 10% |
| 资产负债率（反向）| 5% |

权重可在阶段 5.2 用户自定义。

---

## 五、输出格式

### 5.1 `analysis/benchmark.json` 规范

```json
{
  "meta": {
    "company": "XX 科技",
    "credit_code": "91370200XXXXXXX",
    "benchmark_type": "track_top3",
    "benchmark_year": 2025,
    "generated_at": "2026-04-15T10:00:00+08:00"
  },
  "benchmark_targets": [
    {"name": "TOP1 企业", "selected_by": "revenue_rank=1", "revenue": 250000},
    {"name": "TOP2 企业", "selected_by": "revenue_rank=2", "revenue": 180000},
    {"name": "TOP3 企业", "selected_by": "revenue_rank=3", "revenue": 140000}
  ],
  "comparison": {
    "revenue": {"company": 120000, "benchmark": 190000, "ratio": 0.63, "position": "落后", "color": "orange"},
    "revenue_yoy": {"company": 35, "benchmark": 28, "ratio": 1.25, "position": "领先", "color": "green"},
    "gross_margin": {"company": 32, "benchmark": 38, "ratio": 0.84, "position": "落后", "color": "orange"}
  },
  "overall_score": {
    "score": 3.2,
    "breakdown": { "...": "..." },
    "conclusion": "整体处于赛道中游，营收增速领先但规模与头部差距较大"
  }
}
```

### 5.2 报告章节中的呈现

- **在"一、为什么买"章节**：综合定位评分 + 核心差距判断
- **在"二、买什么"→"标的业务分析"**：市占率对标 + 赛道排名
- **在"二、买什么"→"标的财务分析"**：财务指标 5-6 项对标表 + 雷达图
- **在"二、买什么"→"标的核心能力"**：专利/研发对标

### 5.3 雷达图示例（多维度对比）

```python
import matplotlib.pyplot as plt
import numpy as np

def draw_benchmark_radar(company_data: dict, benchmark_data: dict, output: str):
    """绘制多维度对标雷达图"""
    dimensions = list(company_data.keys())
    company_vals = [company_data[d] for d in dimensions]
    benchmark_vals = [benchmark_data[d] for d in dimensions]

    angles = np.linspace(0, 2*np.pi, len(dimensions), endpoint=False).tolist()
    company_vals += company_vals[:1]
    benchmark_vals += benchmark_vals[:1]
    angles += angles[:1]

    fig, ax = plt.subplots(figsize=(10, 10), subplot_kw=dict(polar=True))
    ax.plot(angles, company_vals, 'o-', linewidth=2, label='本公司', color='#2563EB')
    ax.fill(angles, company_vals, alpha=0.2, color='#2563EB')
    ax.plot(angles, benchmark_vals, 'o-', linewidth=2, label='对标均值', color='#F97316')
    ax.fill(angles, benchmark_vals, alpha=0.2, color='#F97316')
    ax.set_thetagrids(np.degrees(angles[:-1]), dimensions)
    ax.legend(loc='upper right')
    plt.savefig(output, dpi=150, bbox_inches='tight')
```

---

## 六、脚本调用

```bash
# 1. 赛道均值对标
python scripts/report_generator.py benchmark \
  --data data/unified_dataset.json \
  --benchmark-type track_average \
  --target-dims "financial,patent,hr,market" \
  --output analysis/benchmark.json

# 2. 赛道 TOP3 对标
python scripts/report_generator.py benchmark \
  --data data/unified_dataset.json \
  --benchmark-type track_top3 \
  --rank-by revenue \
  --output analysis/benchmark.json

# 3. 同轮次对标
python scripts/report_generator.py benchmark \
  --data data/unified_dataset.json \
  --benchmark-type same_round \
  --round-type "C轮" \
  --year-window 2 \
  --output analysis/benchmark.json

# 4. 自定义对标
python scripts/report_generator.py benchmark \
  --data data/unified_dataset.json \
  --benchmark-type custom \
  --custom-companies "A公司,B公司,C公司" \
  --output analysis/benchmark.json
```
