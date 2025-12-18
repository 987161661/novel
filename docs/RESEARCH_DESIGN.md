# 网络文学流行度量化预测系统 (WNP-QPS) 研究设计方案

## 1. 研究目标
构建一个多因子预测模型，通过输入小说的元数据、文本特征和早期市场反馈，预测该小说在未来周期（如30天、90天）内的流行度（以收藏数、积分或榜单排名为锚点）。

## 2. 变量定义

### 2.1 目标变量 (Dependent Variable, Y)
我们选择以下指标作为“爆火”的代理变量：
- **核心指标**: `total_favorites` (总收藏数) 或 `novel_score` (文章积分)。
- **动态指标**: `growth_rate` (日均收藏增长，需二次采样计算)。

### 2.2 特征向量 (Independent Variables, X)

#### A. 市场硬数据 (Hard Metrics)
| 变量名 | 描述 | 获取方式 | 预期相关性 |
| :--- | :--- | :--- | :--- |
| `chapter_count` | 章节数 | 爬虫 | 正相关 (字数养肥) |
| `word_count` | 总字数 | 爬虫 | 正相关 |
| `comment_count` | 总书评数 | 爬虫 | 强正相关 (活跃度) |
| `nutrient_count` | 营养液数 | 爬虫 | 强正相关 (付费意愿) |
| `click_count` | 非V点击数 | 爬虫 | 正相关 (流量入口) |
| `update_freq` | 更新频率 | 计算(最新章时间-发文时间)/章数 | 强正相关 (勤奋度) |

#### B. 文本质量特征 (Textual Features)
| 变量名 | 描述 | 获取方式 | 预期相关性 |
| :--- | :--- | :--- | :--- |
| `hook_score` | 黄金三章悬念分 | NLP分析 (已实装) | 正相关 |
| `pacing_score` | 节奏感指数 | 平均段落长度 (已实装) | 非线性 (倒U型) |
| `immersion_score` | 五感沉浸度 | 关键词密度 (已实装) | 正相关 |
| `sentiment_variance` | 情感波动方差 | SnowNLP | 正相关 (情绪价值) |
| `dialogue_ratio` | 对话占比 | 符号统计 | 正相关 (轻小说/言情) |

#### C. 元数据特征 (Metadata Features)
| 变量名 | 描述 | 获取方式 | 预期相关性 |
| :--- | :--- | :--- | :--- |
| `title_hot_words` | 标题含热词数 | 词库匹配 | 正相关 |
| `tag_popularity` | 标签热度 | 市场大盘统计 | 正相关 |
| `intro_length` | 简介字数 | 统计 | 弱相关 |

## 3. 算法模型 (Proposed Algorithms)

### v1.0: 加权评分卡 (Weighted Scorecard)
适用于冷启动阶段，人工赋予权重：
$$ Score = 0.4 \times (收藏/字数) + 0.3 \times (评论/点击) + 0.3 \times (NLP质量分) $$

### v2.0: 多元回归 (Multivariate Regression)
当数据量 > 1000 条时：
$$ Y = \beta_0 + \beta_1 X_{meta} + \beta_2 X_{text} + \epsilon $$

### v3.0: 梯度提升树 (XGBoost/LightGBM)
处理非线性特征（例如：字数太少没人看，字数太多太水也没人看，存在最佳区间）。

## 4. 验证与迭代 (Validation)
1. **时间序列验证**: 
   - T0: 抓取新书榜前100名数据。
   - T1 (7天后): 再次抓取，计算真实增长。
   - 比较模型预测的 `Predicted_Potential` 与 `Actual_Growth`。
2. **残差分析**: 找出那些“模型预测会火但没火”或“模型不看好却火了”的特例，进行人工分析（Case Study），修正特征工程。

## 5. 下一步开发计划
1. **爬虫升级**: 抓取积分、收藏、营养液等核心数值。
2. **数据清洗**: 将 "100万+" 转化为 `1000000`，处理缺失值。
3. **特征工程**: 编写 `FeatureExtractor` 类。
4. **模型训练**: 使用 `scikit-learn` 进行初步拟合。
