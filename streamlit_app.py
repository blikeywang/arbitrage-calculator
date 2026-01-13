import streamlit as st
import numpy as np
import matplotlib.pyplot as plt
from matplotlib import rcParams

# 设置中文字体
rcParams['font.sans-serif'] = ['DejaVu Sans', 'Arial Unicode MS', 'SimHei']
rcParams['axes.unicode_minus'] = False

class ArbitrageModel:
    def __init__(self, total_supply: float, pre_market_price: float, pm_threshold_fdv: float, pm_yes_price: float):
        """初始化套利模型参数。"""
        if not (0 <= pm_yes_price <= 1):
            raise ValueError("Polymarket YES 价格必须在 0 到 1 之间。")

        self.total_supply = total_supply
        self.pre_market_price = pre_market_price
        self.pm_threshold_fdv = pm_threshold_fdv
        self.pm_yes_price = pm_yes_price
        self.fdv_pre = self.pre_market_price * self.total_supply

        if self.fdv_pre <= self.pm_threshold_fdv:
            self.warning_message = "⚠️ 警告: 盘前 FDV 不高于 Polymarket 阈值，套利机会可能不明显或不存在。"
        else:
            self.warning_message = None

    def calculate_pnl(self, actual_fdv_tge: float, v_short: float, n_yes: float) -> float:
        """计算给定实际 FDV 下的策略总盈亏。"""
        pnl_short = v_short * (self.fdv_pre - actual_fdv_tge) / self.fdv_pre
        pnl_pm = np.where(actual_fdv_tge > self.pm_threshold_fdv, 
                          n_yes * (1 - self.pm_yes_price), 
                          -n_yes * self.pm_yes_price)
        return pnl_short + pnl_pm

    def get_optimal_n_yes(self, v_short: float) -> float:
        """计算最优的 Polymarket YES 合约份数。"""
        if self.pm_yes_price == 0:
            return float('inf')
        return (v_short * (self.fdv_pre - self.pm_threshold_fdv) / self.fdv_pre) / self.pm_yes_price

    def analyze_strategy(self, v_short: float, n_yes: float, fdv_range_min: float, fdv_range_max: float, num_points: int = 500):
        """分析策略在不同实际 FDV 下的盈亏情况并生成图表。"""
        fdv_range = np.linspace(fdv_range_min, fdv_range_max, num_points)
        pnl_values = self.calculate_pnl(fdv_range, v_short, n_yes)

        if (1 - self.pm_yes_price) != 0:
            upper_breakeven_fdv = self.fdv_pre + (n_yes * (1 - self.pm_yes_price) * self.fdv_pre / v_short)
        else:
            upper_breakeven_fdv = float('inf')

        return fdv_range, pnl_values, upper_breakeven_fdv

    def generate_chart(self, v_short: float, n_yes: float, fdv_range_min: float, fdv_range_max: float):
        """生成盈亏曲线图表。"""
        fdv_range, pnl_values, upper_breakeven_fdv = self.analyze_strategy(v_short, n_yes, fdv_range_min, fdv_range_max)

        fig, ax = plt.subplots(figsize=(12, 7))
        ax.plot(fdv_range / 1e9, pnl_values, label='Strategy PnL', color='blue', linewidth=2.5)
        ax.axhline(0, color='black', linewidth=0.8, linestyle='-', alpha=0.3)
        ax.axvline(x=self.pm_threshold_fdv / 1e9, color='red', linestyle='--', linewidth=2, label=f'PM Threshold: {self.pm_threshold_fdv/1e9:.2f}B')
        ax.axvline(x=self.fdv_pre / 1e9, color='green', linestyle='--', linewidth=2, label=f'Pre-market FDV: {self.fdv_pre/1e9:.2f}B')
        
        if upper_breakeven_fdv != float('inf'):
            ax.axvline(x=upper_breakeven_fdv / 1e9, color='purple', linestyle='--', linewidth=2, label=f'Breakeven: {upper_breakeven_fdv/1e9:.2f}B')
        
        ax.fill_between(fdv_range / 1e9, pnl_values, 0, where=(pnl_values > 0), color='green', alpha=0.2, label='Profit Zone')
        ax.fill_between(fdv_range / 1e9, pnl_values, 0, where=(pnl_values < 0), color='red', alpha=0.2, label='Loss Zone')
        
        ax.set_xlabel('Actual FDV at TGE (Billion $)', fontsize=12, fontweight='bold')
        ax.set_ylabel('Profit / Loss ($)', fontsize=12, fontweight='bold')
        ax.set_title('Arbitrage Strategy: Short Pre-market + Long Polymarket YES', fontsize=14, fontweight='bold')
        ax.legend(fontsize=10, loc='best')
        ax.grid(True, alpha=0.3)
        
        plt.tight_layout()
        return fig

# ============ Streamlit UI ============

st.set_page_config(page_title="Arbitrage Calculator", layout="wide", initial_sidebar_state="expanded")

st.title("🎯 盘前合约 × Polymarket 套利计算器")
st.markdown("---")

# 创建三列布局
col1, col2, col3 = st.columns(3)

with col1:
    st.subheader("📊 代币参数")
    total_supply = st.number_input(
        "代币总供应量",
        value=10_000_000_000,
        min_value=1_000_000,
        step=1_000_000_000,
        help="输入代币的总供应量，单位为个。例如：100亿代币 = 10,000,000,000"
    )
    
    pre_market_price = st.number_input(
        "盘前合约价格 ($)",
        value=0.6,
        min_value=0.0001,
        step=0.01,
        format="%.4f",
        help="盘前市场中代币的当前价格"
    )

with col2:
    st.subheader("🎲 Polymarket 参数")
    pm_threshold_fdv = st.number_input(
        "Polymarket FDV 阈值 ($)",
        value=5_000_000_000,
        min_value=100_000_000,
        step=100_000_000,
        help="Polymarket 预测市场的 FDV 阈值。例如：50亿 = 5,000,000,000"
    )
    
    pm_yes_price = st.slider(
        "Polymarket YES 价格",
        min_value=0.0,
        max_value=1.0,
        value=0.6,
        step=0.01,
        help="Polymarket YES 合约的价格，范围 0 到 1（0 到 100 美分）"
    )

with col3:
    st.subheader("💰 交易参数")
    v_short_nominal = st.number_input(
        "盘前空单名义价值 ($)",
        value=10_000,
        min_value=100,
        step=1_000,
        help="您在盘前市场开空的名义价值"
    )
    
    fdv_range_max = st.number_input(
        "FDV 范围上限 ($)",
        value=10_000_000_000,
        min_value=pm_threshold_fdv + 100_000_000,
        step=1_000_000_000,
        help="用于绘制盈亏曲线的 FDV 范围上限"
    )

st.markdown("---")

# 计算和展示结果
try:
    model = ArbitrageModel(total_supply, pre_market_price, pm_threshold_fdv, pm_yes_price)
    
    if model.warning_message:
        st.warning(model.warning_message)
    
    # 计算最优 N_yes
    n_yes_optimal = model.get_optimal_n_yes(v_short_nominal)
    
    # 创建结果展示区域
    st.subheader("📈 计算结果")
    
    result_col1, result_col2, result_col3, result_col4 = st.columns(4)
    
    with result_col1:
        st.metric(
            "盘前 FDV",
            f"${model.fdv_pre / 1e9:.2f}B",
            delta=f"{(model.fdv_pre / pm_threshold_fdv - 1) * 100:.1f}% vs PM 阈值"
        )
    
    with result_col2:
        st.metric(
            "PM YES 份数",
            f"{n_yes_optimal:.0f}",
            delta=f"单价 ${pm_yes_price:.2f}"
        )
    
    with result_col3:
        upper_be = model.fdv_pre + (n_yes_optimal * (1 - pm_yes_price) * model.fdv_pre / v_short_nominal) if (1 - pm_yes_price) != 0 else float('inf')
        if upper_be != float('inf'):
            st.metric(
                "盈亏平衡上限",
                f"${upper_be / 1e9:.2f}B",
                delta=f"{(upper_be / model.fdv_pre - 1) * 100:.1f}% vs 盘前价"
            )
        else:
            st.metric("盈亏平衡上限", "无限大", delta="不适用")
    
    with result_col4:
        profit_at_threshold = model.calculate_pnl(pm_threshold_fdv, v_short_nominal, n_yes_optimal)
        st.metric(
            "PM 阈值处盈亏",
            f"${profit_at_threshold:.2f}",
            delta="设计目标"
        )
    
    st.markdown("---")
    
    # 关键盈亏点分析
    st.subheader("🔍 关键盈亏点分析")
    
    fdv_range_min = pm_threshold_fdv * 0.4  # 自动计算下限
    test_fdvs = [
        fdv_range_min,
        pm_threshold_fdv * 0.8,
        pm_threshold_fdv,
        model.fdv_pre,
        (model.fdv_pre + upper_be) / 2 if upper_be != float('inf') else model.fdv_pre * 1.5,
        upper_be if upper_be != float('inf') else model.fdv_pre * 2,
        fdv_range_max
    ]
    
    analysis_data = []
    for fdv in test_fdvs:
        if fdv == float('inf') or fdv < 0:
            continue
        pnl = model.calculate_pnl(fdv, v_short_nominal, n_yes_optimal)
        status = "✅ 盈利" if pnl > 0 else "❌ 亏损" if pnl < 0 else "⚪ 平衡"
        analysis_data.append({
            "FDV 情景": f"${fdv / 1e9:.2f}B",
            "盈亏 ($)": f"${pnl:,.2f}",
            "状态": status,
            "收益率": f"{(pnl / v_short_nominal) * 100:.2f}%"
        })
    
    st.dataframe(analysis_data, use_container_width=True)
    
    st.markdown("---")
    
    # 生成图表
    st.subheader("📊 盈亏曲线")
    fig = model.generate_chart(v_short_nominal, n_yes_optimal, fdv_range_min, fdv_range_max)
    st.pyplot(fig)
    
    st.markdown("---")
    
    # 策略说明
    st.subheader("💡 策略说明")
    st.markdown(f"""
    **策略构成：**
    - 🔴 **盘前空单**：在盘前市场以 ${pre_market_price:.4f} 的价格开空 ${v_short_nominal:,.0f} 的代币
    - 🟢 **Polymarket 多头**：在 Polymarket 买入 {n_yes_optimal:.0f} 份 YES 合约（单价 ${pm_yes_price:.2f}）
    
    **盈利逻辑：**
    - 当实际 FDV 低于 **${upper_be / 1e9:.2f}B** 时，策略盈利
    - 当实际 FDV 在 **${pm_threshold_fdv / 1e9:.2f}B 到 ${model.fdv_pre / 1e9:.2f}B** 之间时，盈利最稳定
    - 当实际 FDV 暴跌至 **${pm_threshold_fdv / 1e9:.2f}B 以下** 时，盈利潜力最大
    
    **风险点：**
    - ⚠️ 如果实际 FDV 超过 **${upper_be / 1e9:.2f}B**，策略将遭受亏损
    - 流动性风险：盘前合约和 Polymarket 的流动性可能不足
    - 基差风险：盘前合约结算价与 TGE 现货价可能存在偏差
    """)

except ValueError as e:
    st.error(f"❌ 错误: {e}")
except Exception as e:
    st.error(f"❌ 计算错误: {str(e)}")

st.markdown("---")
st.caption("⚖️ 免责声明：本工具仅供参考，不构成投资建议。请在实际操作中谨慎评估风险。")
