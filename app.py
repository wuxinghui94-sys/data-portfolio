import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import datetime
import io
import re

# =============================================================================
# 1. 页面配置与极简决策型大屏 CSS
# =============================================================================
st.set_page_config(
    page_title="渠道投放经营决策中心（异动预警 · 四象限 · 预算模拟）",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .block-container { padding-top: 1.1rem; padding-bottom: 2rem; }
    .hero-pill {
        display: inline-block; padding: 3px 12px; border-radius: 999px;
        background: #eff6ff; color: #1e3a8a; font-weight: 700; font-size: 12.5px; margin-bottom: 4px;
    }
    .demo-note {
        background: #f8fafc; border: 1px solid #e2e8f0; border-left: 3.5px solid #1e3a8a;
        border-radius: 8px; padding: 8px 14px; font-size: 12.5px; color: #475569; margin-bottom: 14px;
    }
    .kpi-card {
        background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px;
        padding: 15px 18px; box-shadow: 0 1px 3px rgba(15,23,42,0.04); margin-bottom: 10px;
    }
    .kpi-title { font-size: 12px; color: #64748b; font-weight: 600; margin-bottom: 4px; }
    .kpi-val { font-size: 26px; font-weight: 800; color: #0f172a; line-height: 1.15; }
    .kpi-sub { font-size: 11.8px; color: #64748b; margin-top: 5px; }
    .delta-up { color: #059669; font-weight: 700; }
    .delta-down { color: #dc2626; font-weight: 700; }

    /* 自动异动诊断卡片 */
    .alert-box {
        border-radius: 10px; padding: 12px 15px; margin-bottom: 10px; font-size: 13px; line-height: 1.55;
    }
    .alert-red { background: #fef2f2; border: 1px solid #fecaca; border-left: 4px solid #dc2626; color: #7f1d1d; }
    .alert-green { background: #ecfdf5; border: 1px solid #a7f3d0; border-left: 4px solid #059669; color: #064e3b; }
    .alert-amber { background: #fffbeb; border: 1px solid #fde68a; border-left: 4px solid #d97706; color: #78350f; }

    /* 模拟器结果卡片 */
    .sim-card {
        background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
        color: #ffffff; border-radius: 12px; padding: 18px 20px; margin-top: 8px;
    }
    .sim-label { font-size: 12px; color: #bfdbfe; }
    .sim-val { font-size: 24px; font-weight: 800; margin: 2px 0 6px; }
    .sim-sub { font-size: 12px; color: #dbeafe; }

    [data-testid="stElementToolbar"] button[title*="CSV"],
    [data-testid="stElementToolbar"] button[title*="csv"] { display: none !important; }
</style>
""", unsafe_allow_html=True)

# =============================================================================
# 2. 业务线配置与 100% 仿真数据引擎（含真实合理的“亏损渠道 vs 明星渠道”分化）
# =============================================================================
PROJECT_LIST = [
    "业务线 A（高客单年度会员）",
    "业务线 B（核心增长训练营）",
    "业务线 C（新客体验转化线）",
]

# (渠道名称, 基础线索量, 基础转化率, 基础单粉成本CAC, 直播占比, 退单率)
# 刻意设计清晰的商业分化：有明星高ROI渠道、有潜力小体量渠道、也有高耗亏损(ROI<1)渠道，供决策引擎诊断！
ALL_CHANNELS_MAP = {
    "业务线 A（高客单年度会员）": [
        ("短视频信息流 A", 460, 0.044, 138, 0.62, 0.085),   # 大体量主力，ROI ~1.27（明星扩量）
        ("信息流竞价广告 B", 340, 0.031, 152, 0.56, 0.112), # 高耗低效，ROI ~0.81（亏损止血！）
        ("平台小店直投 C", 210, 0.049, 132, 0.64, 0.068),   # 明星稳健，ROI ~1.48
        ("图文内容种草 D", 145, 0.062, 148, 0.44, 0.048),   # 潜力黑马，ROI ~1.67
        ("搜索精准广告 E", 95,  0.071, 165, 0.38, 0.032),   # 潜力精准，ROI ~1.71
        ("泛信息流测投 F", 160, 0.025, 136, 0.52, 0.125),   # 测投亏损，ROI ~0.73（止血！）
        ("私域裂变转介绍", 70,  0.088, 48,  0.34, 0.022),   # 超高ROI口碑池
    ],
    "业务线 B（核心增长训练营）": [
        ("短视频信息流 A", 410, 0.052, 76,  0.60, 0.062),
        ("平台小店直投 C", 250, 0.058, 74,  0.64, 0.054),
        ("达人直播引流 C", 210, 0.036, 84,  0.72, 0.098),   # ROI < 1 预警
        ("低门槛体验引流 D", 320, 0.029, 68, 0.54, 0.105),  # ROI < 1 预警
        ("图文内容种草 E", 135, 0.068, 86,  0.42, 0.042),
    ],
    "业务线 C（新客体验转化线）": [
        ("短视频信息流 A", 300, 0.046, 118, 0.58, 0.072),
        ("官方直播间引流 B", 220, 0.056, 122, 0.68, 0.058),
        ("高意向体验直投 C", 130, 0.076, 158, 0.48, 0.040),
        ("社交信息流测投 D", 180, 0.028, 134, 0.52, 0.115), # ROI < 1 预警
    ],
}

UNIT_PRICE_MAP = {
    "业务线 A（高客单年度会员）": 3980.0,
    "业务线 B（核心增长训练营）": 1980.0,
    "业务线 C（新客体验转化线）": 3680.0,
}

def format_period_axis_label(p_str):
    if not p_str or pd.isna(p_str):
        return ""
    clean = re.sub(r'[\(（].*?[\)）]', '', str(p_str).strip()).strip()
    return clean if clean else str(p_str).strip()

def classify_quadrant(row, median_cost):
    roi = row["roi"]
    cost = row["总成本"]
    if roi < 1.0:
        return "🔴 亏损止血区 (ROI<1.0)"
    elif roi >= 1.25 and cost >= median_cost:
        return "🟢 明星扩量区 (高量高ROI)"
    elif roi >= 1.25 and cost < median_cost:
        return "🔵 潜力黑马区 (低量高ROI)"
    else:
        return "🟡 薄利优化区 (1.0≤ROI<1.25)"

def _make_record(proj_name, key_col, key_val, ch_name, leads, conv_rate, cac, live_ratio, refund_rate, unit_price, rng, date_val="", live_delta=0):
    leads = max(20, int(round(leads * rng.uniform(0.90, 1.12))) + live_delta)
    cr = max(0.014, conv_rate * rng.uniform(0.88, 1.12))
    total_conv = max(1, int(round(leads * cr)))
    actual_cr = total_conv / leads
    live_conv = int(round(total_conv * np.clip(live_ratio * rng.uniform(0.92, 1.08), 0.25, 0.85)))
    chat_conv = max(0, total_conv - live_conv)
    actual_cac = round(cac * rng.uniform(0.93, 1.08), 2)
    cost = round(leads * actual_cac, 2)
    revenue = round(total_conv * unit_price, 2)
    roi = (revenue / cost) if cost > 0 else 0.0
    profit = round(revenue - cost, 2)
    refund = int(round(total_conv * refund_rate * rng.uniform(0.75, 1.25)))
    refund_denom = refund + total_conv
    actual_ref_rate = (refund / refund_denom) if refund_denom > 0 else 0.0
    rec = {
        key_col: key_val, "渠道名称": ch_name, "线索量": leads,
        "总转化率": actual_cr, "总转化量": float(total_conv),
        "直播转化": float(live_conv), "直播占比": (live_conv / total_conv) if total_conv > 0 else 0.0,
        "私聊转化": float(chat_conv), "私聊占比": (chat_conv / total_conv) if total_conv > 0 else 0.0,
        "单粉成本": actual_cac, "总成本": cost, "总销售额": revenue,
        "roi": roi, "总盈亏": profit, "正式课退单": refund, "正式课总退单率": actual_ref_rate,
        "项目": proj_name
    }
    if key_col == "当前期次":
        rec["开课时间"] = date_val
    return rec

@st.cache_data(ttl=600)
def load_dashboard_data(refresh_tick=0):
    all_data = {}
    period_templates = {
        "业务线 A（高客单年度会员）": [("第106期 (10.26)", "202X-10-26"), ("第105期 (10.19)", "202X-10-19"), ("第104期 (10.12)", "202X-10-12"), ("第103期 (10.05)", "202X-10-05"), ("第102期 (09.28)", "202X-09-28"), ("第101期 (09.21)", "202X-09-21")],
        "业务线 B（核心增长训练营）": [("第36期 (10.26)", "202X-10-26"), ("第35期 (10.19)", "202X-10-19"), ("第34期 (10.12)", "202X-10-12"), ("第33期 (10.06)", "202X-10-06"), ("第32期 (09.29)", "202X-09-29"), ("第31期 (09.22)", "202X-09-22")],
        "业务线 C（新客体验转化线）": [("第15期 (10.25)", "202X-10-25"), ("第14期 (10.18)", "202X-10-18"), ("第13期 (10.11)", "202X-10-11"), ("第12期 (10.04)", "202X-10-04"), ("第11期 (09.27)", "202X-09-27")],
    }
    months = ["202X年10月", "202X年09月", "202X年08月"]

    for p_idx, proj_name in enumerate(PROJECT_LIST):
        rng = np.random.default_rng(202612 + p_idx * 101)
        unit_price = UNIT_PRICE_MAP[proj_name]
        channels = ALL_CHANNELS_MAP[proj_name]

        p_rows = []
        for idx, (p_label, p_date) in enumerate(period_templates[proj_name]):
            trend = 1.0 + (len(period_templates[proj_name]) - idx) * 0.015
            for ch_name, bl, bcr, bcac, lr, rr in channels:
                live_delta = int((refresh_tick * 3) % 12) if idx == 0 else 0
                p_rows.append(_make_record(proj_name, "当前期次", p_label, ch_name, bl, bcr * trend, bcac, lr, rr, unit_price, rng, date_val=p_date, live_delta=live_delta))
        period_df = pd.DataFrame(p_rows)

        m_rows = []
        for m_idx, m_label in enumerate(months):
            m_boost = 1.0 + (2 - m_idx) * 0.02
            for ch_name, bl, bcr, bcac, lr, rr in channels:
                m_rows.append(_make_record(proj_name, "月份标签", m_label, ch_name, bl * 4, bcr * m_boost, bcac, lr, rr, unit_price, rng))
        monthly_df = pd.DataFrame(m_rows)

        team_monthly_df = pd.DataFrame()
        if proj_name == "业务线 A（高客单年度会员）":
            tm_rows = []
            for t_name, vf, cf, cacf in [("10月运营A组", 1.15, 1.08, 0.96), ("10月运营B组", 0.95, 0.96, 1.03), ("10月运营C组", 0.85, 1.12, 0.93)]:
                for ch_name, bl, bcr, bcac, lr, rr in channels:
                    tm_rows.append(_make_record(proj_name, "月份标签", t_name, ch_name, bl * 1.4 * vf, bcr * cf, bcac * cacf, lr, rr, unit_price, rng))
            team_monthly_df = pd.DataFrame(tm_rows)

        all_data[proj_name] = {"period_df": period_df, "monthly_df": monthly_df, "team_monthly_df": team_monthly_df}
    return all_data

def aggregate_overall_by_period(df_in):
    order = list(dict.fromkeys(df_in["当前期次"]))
    rows = []
    for p, g in df_in.groupby("当前期次", sort=False):
        leads = g["线索量"].sum()
        conv = g["总转化量"].sum()
        cost = g["总成本"].sum()
        rev = g["总销售额"].sum()
        ref = g["正式课退单"].sum()
        rows.append({
            "当前期次": p, "期次简称": format_period_axis_label(p),
            "线索量": leads, "总转化量": conv,
            "总转化率": conv / leads if leads > 0 else 0.0,
            "总成本": cost, "总销售额": rev,
            "roi": rev / cost if cost > 0 else 0.0,
            "总盈亏": rev - cost,
            "单粉成本": cost / leads if leads > 0 else 0.0,
            "正式课退单": ref,
            "正式课总退单率": ref / (ref + conv) if (ref + conv) > 0 else 0.0,
        })
    res = pd.DataFrame(rows)
    res["idx"] = res["当前期次"].apply(lambda x: order.index(x))
    return res.sort_values("idx", ascending=False).drop(columns=["idx"])  # 时间正序（旧 -> 新）

# =============================================================================
# 3. 侧边栏控制
# =============================================================================
if "roi_refresh_tick" not in st.session_state:
    st.session_state["roi_refresh_tick"] = 0
if "roi_sync_time" not in st.session_state:
    st.session_state["roi_sync_time"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

with st.sidebar:
    st.markdown("## 🎯 渠道经营决策中心")
    st.caption("作者：吴幸晖 ｜ 决策型看板重构版")

    if st.button("🔄 模拟拉取最新实时数据", use_container_width=True, type="primary"):
        st.session_state["roi_refresh_tick"] += 1
        st.session_state["roi_sync_time"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        st.cache_data.clear()
        st.rerun()
    st.caption(f"最近同步：{st.session_state['roi_sync_time']}")
    st.markdown("---")

    selected_project = st.radio("🏢 切换业务线", options=PROJECT_LIST, index=0)
    data_bundle = load_dashboard_data(st.session_state["roi_refresh_tick"])
    period_df = data_bundle[selected_project]["period_df"]
    monthly_df = data_bundle[selected_project]["monthly_df"]
    team_monthly_df = data_bundle[selected_project]["team_monthly_df"]

    all_periods = list(dict.fromkeys(period_df["当前期次"]))
    selected_period = st.selectbox("📌 诊断目标期次", options=all_periods, index=0)

    st.markdown("---")
    st.markdown("""
    <div style='font-size:11.8px;color:#64748b;line-height:1.65;'>
        <b>为什么重构为决策型看板？</b><br>
        告别“只堆图表让老板自己找问题”的指标超市：<br>
        1. 首屏自动扫描输出 <b>止血/扩量/退费预警</b><br>
        2. <b>四象限矩阵</b> 一图定位投放优劣<br>
        3. <b>What-If 模拟器</b> 量化预算调整收益（含边际衰减假设）
    </div>
    """, unsafe_allow_html=True)

# 头部
st.markdown(f"<div class='hero-pill'>{selected_project} ｜ 当前诊断：{selected_period}</div>", unsafe_allow_html=True)
st.title("🎯 渠道投放经营决策与异动诊断中心")
st.markdown("""
<div class='demo-note'>
    🛡️ <strong>合规脱敏说明</strong>：本看板的分析框架、指标口径与决策模型还原自真实业务中台实战；为遵守企业数据安全规范，公开版已对业务题材、渠道名称及绝对数值做泛化与仿真处理。
</div>
""", unsafe_allow_html=True)

# 4 个清爽的主次分明 Tab（决策优先，明细收后）
tab_exec, tab_trend, tab_month, tab_detail = st.tabs([
    "🧠 经营决策总览（预警 · 四象限 · 预算模拟）",
    "📈 渠道跨期趋势追踪",
    "🗓️ 月度大盘与团队 PK",
    "📋 详细数据与 Excel 导出"
])

# =============================================================================
# TAB 1: 经营决策总览（0 次点击直出结论！）
# =============================================================================
with tab_exec:
    p_curr = period_df[period_df["当前期次"] == selected_period].copy()
    p_idx_in_list = all_periods.index(selected_period)
    has_prev = (p_idx_in_list + 1 < len(all_periods))
    p_prev = period_df[period_df["当前期次"] == all_periods[p_idx_in_list + 1]].copy() if has_prev else pd.DataFrame()

    # 当期汇总指标
    c_leads = p_curr["线索量"].sum()
    c_conv = p_curr["总转化量"].sum()
    c_cr = c_conv / c_leads if c_leads > 0 else 0.0
    c_cost = p_curr["总成本"].sum()
    c_rev = p_curr["总销售额"].sum()
    c_roi = c_rev / c_cost if c_cost > 0 else 0.0
    c_profit = c_rev - c_cost
    c_cac = c_cost / c_leads if c_leads > 0 else 0.0
    c_ref = p_curr["正式课退单"].sum()
    c_ref_rate = c_ref / (c_ref + c_conv) if (c_ref + c_conv) > 0 else 0.0

    # 上期环比计算
    roi_delta_html = cr_delta_html = cac_delta_html = ref_delta_html = "基准期次"
    if has_prev and not p_prev.empty:
        pl = p_prev["线索量"].sum()
        pc = p_prev["总转化量"].sum()
        p_cr = pc / pl if pl > 0 else 0.0
        p_cost = p_prev["总成本"].sum()
        p_rev = p_prev["总销售额"].sum()
        p_roi = p_rev / p_cost if p_cost > 0 else 0.0
        p_cac = p_cost / pl if pl > 0 else 0.0
        p_ref = p_prev["正式课退单"].sum()
        p_ref_rate = p_ref / (p_ref + pc) if (p_ref + pc) > 0 else 0.0

        d_roi = c_roi - p_roi
        d_cr = (c_cr - p_cr) * 100
        d_cac = c_cac - p_cac
        d_ref = (c_ref_rate - p_ref_rate) * 100

        roi_delta_html = f"较上期 <span class='{'delta-up' if d_roi>=0 else 'delta-down'}'>{d_roi:+.2f}</span>"
        cr_delta_html = f"较上期 <span class='{'delta-up' if d_cr>=0 else 'delta-down'}'>{d_cr:+.2f}pp</span>"
        cac_delta_html = f"较上期 <span class='{'delta-up' if d_cac<=0 else 'delta-down'}'>¥{d_cac:+.1f}</span>"
        ref_delta_html = f"较上期 <span class='{'delta-up' if d_ref<=0 else 'delta-down'}'>{d_ref:+.2f}pp</span>"

    # 1. 顶部 4 张带环比的核心经营卡
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.markdown(f"<div class='kpi-card' style='border-top:3px solid {'#059669' if c_roi>=1 else '#dc2626'};'><div class='kpi-title'>💹 本期综合 ROI</div><div class='kpi-val' style='color:{'#059669' if c_roi>=1 else '#dc2626'};'>{c_roi:.2f}</div><div class='kpi-sub'>{roi_delta_html} ｜ 净盈亏 ¥{c_profit:,.0f}</div></div>", unsafe_allow_html=True)
    with k2:
        st.markdown(f"<div class='kpi-card' style='border-top:3px solid #2563eb;'><div class='kpi-title'>🔥 综合转化率</div><div class='kpi-val' style='color:#1e3a8a;'>{c_cr:.2%}</div><div class='kpi-sub'>{cr_delta_html} ｜ {int(c_conv)} 单 / {int(c_leads):,} 线索</div></div>", unsafe_allow_html=True)
    with k3:
        st.markdown(f"<div class='kpi-card' style='border-top:3px solid #0284c7;'><div class='kpi-title'>💸 单粉平均成本 (CAC)</div><div class='kpi-val'>¥{c_cac:.1f}</div><div class='kpi-sub'>{cac_delta_html} ｜ 总消耗 ¥{c_cost:,.0f}</div></div>", unsafe_allow_html=True)
    with k4:
        st.markdown(f"<div class='kpi-card' style='border-top:3px solid {'#dc2626' if c_ref_rate>0.08 else '#059669'};'><div class='kpi-title'>↩️ 正式课退单率</div><div class='kpi-val' style='color:{'#dc2626' if c_ref_rate>0.08 else '#0f172a'};'>{c_ref_rate:.2%}</div><div class='kpi-sub'>{ref_delta_html} ｜ 退单 {int(c_ref)} 单</div></div>", unsafe_allow_html=True)

    # 2. 自动异动诊断与决策建议（由真实筛选数据动态生成！）
    st.markdown("### 🚨 本期自动异动诊断与行动建议")
    loss_df = p_curr[p_curr["roi"] < 1.0].sort_values("总盈亏")
    best_row = p_curr.sort_values("roi", ascending=False).iloc[0]
    high_ref_row = p_curr.sort_values("正式课总退单率", ascending=False).iloc[0]

    a1, a2, a3 = st.columns(3)
    with a1:
        if not loss_df.empty:
            loss_names = "、".join(loss_df["渠道名称"].tolist())
            loss_amt = abs(loss_df["总盈亏"].sum())
            loss_cost_share = loss_df["总成本"].sum() / c_cost * 100
            st.markdown(f"""
            <div class='alert-box alert-red'>
                <b>🔴 亏损止血预警（{len(loss_df)} 个渠道 ROI &lt; 1.0）</b><br>
                <b>{loss_names}</b> 消耗了本期 <b>{loss_cost_share:.1f}%</b> 的预算，但累计净亏损 <b>¥{loss_amt:,.0f}</b>。<br>
                👉 <b>建议动作：</b>立即下调上述渠道 30%~50% 预算，排查素材定向与低意向线索占比。
            </div>
            """, unsafe_allow_html=True)
        else:
            st.markdown("<div class='alert-box alert-green'><b>🟢 全渠道盈利健康</b><br>本期所有渠道 ROI 均达保本线（≥ 1.0）以上，无亏损黑洞渠道。</div>", unsafe_allow_html=True)
    with a2:
        st.markdown(f"""
        <div class='alert-box alert-green'>
            <b>🟢 核心扩量机会发现</b><br>
            <b>{best_row['渠道名称']}</b> 本期 ROI 达 <b>{best_row['roi']:.2f}</b>，转化率 <b>{best_row['总转化率']:.2%}</b>（高于大盘 {(best_row['总转化率']-c_cr)*100:+.2f}pp），净赚 <b>¥{best_row['总盈亏']:,.0f}</b>。<br>
            👉 <b>建议动作：</b>在控住单粉成本的前提下优先承接低效渠道释放出的预算。
        </div>
        """, unsafe_allow_html=True)
    with a3:
        st.markdown(f"""
        <div class='alert-box alert-amber'>
            <b>🟡 质量与退单风险提示</b><br>
            <b>{high_ref_row['渠道名称']}</b> 退单率达 <b>{high_ref_row['正式课总退单率']:.2%}</b>（退单 {int(high_ref_row['正式课退单'])} 单），显著高于大盘均值（{c_ref_rate:.2%}）。<br>
            👉 <b>建议动作：</b>抽检该渠道近 3 天成交录音与企微记录，核查是否存在前端过度承诺。
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")

    # 3. 四象限决策矩阵 + What-If 预算重配模拟器 并排呈现！
    col_mat, col_sim = st.columns([1.32, 1])

    with col_mat:
        st.markdown("### 🎯 渠道投放四象限决策矩阵（一图定预算）")
        med_cost = p_curr["总成本"].median()
        p_curr["决策象限"] = p_curr.apply(lambda r: classify_quadrant(r, med_cost), axis=1)

        color_map = {
            "🟢 明星扩量区 (高量高ROI)": "#059669",
            "🔵 潜力黑马区 (低量高ROI)": "#2563eb",
            "🟡 薄利优化区 (1.0≤ROI<1.25)": "#f59e0b",
            "🔴 亏损止血区 (ROI<1.0)": "#dc2626",
        }

        fig_q = px.scatter(
            p_curr,
            x="总成本",
            y="roi",
            size="总转化量",
            color="决策象限",
            text="渠道名称",
            color_discrete_map=color_map,
            size_max=42,
            hover_data={
                "线索量": ":,",
                "总转化量": ":.0f",
                "总转化率": ":.2%",
                "总盈亏": ":,.0f",
                "总成本": ":,.0f",
                "roi": ":.2f",
            }
        )
        fig_q.update_traces(textposition="top center", textfont=dict(size=11, color="#1e293b"))
        fig_q.add_hline(y=1.0, line_dash="dash", line_color="#dc2626", line_width=1.5, annotation_text="ROI = 1.0 保本红线", annotation_position="bottom right", annotation_font_color="#dc2626")
        fig_q.add_hline(y=1.25, line_dash="dot", line_color="#059669", line_width=1.2, annotation_text="ROI = 1.25 扩量线", annotation_position="top right", annotation_font_color="#059669")
        fig_q.add_vline(x=med_cost, line_dash="dot", line_color="#94a3b8", line_width=1.2, annotation_text="中位投入线", annotation_position="top left")
        max_y = max(p_curr["roi"].max() * 1.22, 1.8)
        fig_q.update_layout(
            xaxis_title="渠道总投放成本 (¥ · 体量维度)",
            yaxis_title="渠道 ROI (产出效率维度)",
            yaxis_range=[0.3, max_y],
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title=""),
            height=430,
            margin=dict(l=10, r=15, t=45, b=40),
            plot_bgcolor="#ffffff",
        )
        fig_q.update_xaxes(showgrid=True, gridcolor="#f1f5f9")
        fig_q.update_yaxes(showgrid=True, gridcolor="#f1f5f9")
        st.plotly_chart(fig_q, use_container_width=True)

    with col_sim:
        st.markdown("### 🎛️ What-If 预算重配收益模拟器")
        st.caption("拖动滑块测算：把亏损/尾部渠道预算挪给高 ROI 渠道后，考虑扩量边际衰减的真实净收益改善。")

        cut_pct = st.slider("1️⃣ 低效渠道（ROI < 1.0 或尾部渠道）预算缩减比例", min_value=0, max_value=80, value=40, step=5, format="%d%%")
        decay_pct = st.slider("2️⃣ 高 ROI 渠道承接扩量后的「边际效率衰减率」", min_value=0, max_value=30, value=10, step=5, format="%d%%", help="真实投放中扩量必然伴随单粉成本上涨或转化微降，加入衰减系数防止纸上谈兵的线性虚高测算。")

        # 确定源渠道（ROI < 1.0，若无则取 ROI 最低的 1 个）和目标扩量池（ROI >= 1.25，排除转介绍这种不可直接买量的口碑池）
        src_mask = p_curr["roi"] < 1.0
        if not src_mask.any():
            min_ch = p_curr.sort_values("roi").iloc[0]["渠道名称"]
            src_mask = p_curr["渠道名称"] == min_ch
        dst_mask = (~src_mask) & (p_curr["roi"] >= 1.2) & (~p_curr["渠道名称"].str.contains("裂变|转介绍"))
        if not dst_mask.any():
            dst_mask = ~src_mask

        freed_budget = p_curr.loc[src_mask, "总成本"].sum() * (cut_pct / 100.0)
        lost_rev = p_curr.loc[src_mask, "总销售额"].sum() * (cut_pct / 100.0)

        # 目标池加权平均 ROI × (1 - 边际衰减率)
        dst_cost_sum = p_curr.loc[dst_mask, "总成本"].sum()
        dst_rev_sum = p_curr.loc[dst_mask, "总销售额"].sum()
        dst_avg_roi = (dst_rev_sum / dst_cost_sum) if dst_cost_sum > 0 else c_roi
        effective_new_roi = dst_avg_roi * (1.0 - decay_pct / 100.0)
        gained_rev = freed_budget * effective_new_roi

        sim_rev = c_rev - lost_rev + gained_rev
        sim_profit = sim_rev - c_cost  # 总预算不变，纯结构重配！
        sim_roi = sim_rev / c_cost if c_cost > 0 else 0.0
        profit_gain = sim_profit - c_profit

        st.markdown(f"""
        <div class='sim-card'>
            <div class='sim-label'>总预算不变（¥{c_cost:,.0f}），转移 ¥{freed_budget:,.0f} 预算后的预计收益</div>
            <div class='sim-val'>净盈亏改善：{'+' if profit_gain>=0 else ''}¥{profit_gain:,.0f}</div>
            <div class='sim-sub'>
                大盘 ROI：<b>{c_roi:.2f} → {sim_roi:.2f}</b>（{sim_roi - c_roi:+.2f}）<br>
                预计总销售额：¥{c_rev:,.0f} → <b>¥{sim_rev:,.0f}</b>（目标池折后 ROI ≈ {effective_new_roi:.2f}）
            </div>
        </div>
        """, unsafe_allow_html=True)

        # 现状 vs 模拟 对比小图
        fig_sim = go.Figure(data=[
            go.Bar(name="现状", x=["总销售额", "净盈亏"], y=[c_rev, c_profit], marker_color="#94a3b8", text=[f"¥{c_rev/10000:.1f}万", f"¥{c_profit/10000:.1f}万"], textposition="outside"),
            go.Bar(name="重配模拟", x=["总销售额", "净盈亏"], y=[sim_rev, sim_profit], marker_color="#2563eb", text=[f"¥{sim_rev/10000:.1f}万", f"¥{sim_profit/10000:.1f}万"], textposition="outside"),
        ])
        fig_sim.update_layout(
            barmode="group", height=220, margin=dict(l=5, r=5, t=28, b=10),
            legend=dict(orientation="h", y=1.18, x=0.5, xanchor="center"),
            yaxis=dict(showgrid=True, gridcolor="#f1f5f9", title=""),
            plot_bgcolor="#ffffff",
        )
        st.plotly_chart(fig_sim, use_container_width=True)

# =============================================================================
# TAB 2: 渠道跨期趋势追踪
# =============================================================================
with tab_trend:
    st.markdown("### 📈 跨期次走势与异常波动追踪")
    view_mode = st.radio("分析视角", options=["🌐 全渠道大盘合并走势（清爽单线）", "🔍 指定渠道跨期对比"], horizontal=True)
    all_ch = list(dict.fromkeys(period_df["渠道名称"]))

    if view_mode.startswith("🌐"):
        ov = aggregate_overall_by_period(period_df)
        t_c1, t_c2 = st.columns(2)
        with t_c1:
            fig_t1 = go.Figure()
            fig_t1.add_trace(go.Bar(name="总线索量", x=ov["期次简称"], y=ov["线索量"], marker_color="#cbd5e1", yaxis="y2"))
            fig_t1.add_trace(go.Scatter(name="综合转化率", x=ov["期次简称"], y=ov["总转化率"], mode="lines+markers+text", text=ov["总转化率"].apply(lambda x: f"{x:.2%}"), textposition="top center", line=dict(color="#2563eb", width=3), yaxis="y"))
            fig_t1.update_layout(title="大盘线索量 vs 综合转化率走势", yaxis=dict(title="转化率", tickformat=".1%", rangemode="tozero"), yaxis2=dict(title="线索量", overlaying="y", side="right", showgrid=False), legend=dict(orientation="h", y=1.12), height=370)
            st.plotly_chart(fig_t1, use_container_width=True)
        with t_c2:
            fig_t2 = go.Figure()
            bar_cols = ["#059669" if r >= 1.0 else "#dc2626" for r in ov["roi"]]
            fig_t2.add_trace(go.Bar(name="大盘 ROI", x=ov["期次简称"], y=ov["roi"], marker_color=bar_cols, text=ov["roi"].apply(lambda x: f"{x:.2f}"), textposition="outside"))
            fig_t2.add_hline(y=1.0, line_dash="dash", line_color="#dc2626", annotation_text="保本 1.0")
            fig_t2.update_layout(title="大盘 ROI 跨期走势", yaxis=dict(title="ROI", range=[0, max(ov["roi"].max()*1.25, 1.5)]), height=370)
            st.plotly_chart(fig_t2, use_container_width=True)
    else:
        sel_chs = st.multiselect("选择需要对比的渠道（建议 2~4 个）", options=all_ch, default=all_ch[:3])
        if sel_chs:
            sub = period_df[period_df["渠道名称"].isin(sel_chs)].copy()
            sub["期次简称"] = sub["当前期次"].apply(format_period_axis_label)
            p_ord_asc = [format_period_axis_label(p) for p in reversed(all_periods)]
            sub["ord"] = sub["期次简称"].apply(lambda x: p_ord_asc.index(x))
            sub = sub.sort_values("ord")

            t_c1, t_c2 = st.columns(2)
            with t_c1:
                fig_mc = px.line(sub, x="期次简称", y="总转化率", color="渠道名称", markers=True, title="分渠道转化率跨期走势")
                fig_mc.update_yaxes(tickformat=".1%")
                fig_mc.update_layout(height=370, legend=dict(orientation="h", y=1.15, title=""))
                st.plotly_chart(fig_mc, use_container_width=True)
            with t_c2:
                fig_mr = px.line(sub, x="期次简称", y="roi", color="渠道名称", markers=True, title="分渠道 ROI 跨期走势")
                fig_mr.add_hline(y=1.0, line_dash="dash", line_color="#dc2626", annotation_text="保本 1.0")
                fig_mr.update_layout(height=370, legend=dict(orientation="h", y=1.15, title=""))
                st.plotly_chart(fig_mr, use_container_width=True)

# =============================================================================
# TAB 3: 月度大盘与团队 PK
# =============================================================================
with tab_month:
    st.markdown("### 🗓️ 月度经营复盘与运营团队横向 PK")
    has_team = not team_monthly_df.empty
    m_mode = st.radio("月度视角", options=["全业务线月度汇总", "运营团队横向 PK（A组 / B组 / C组）"], horizontal=True) if has_team else "全业务线月度汇总"

    if m_mode == "全业务线月度汇总":
        m_list = list(dict.fromkeys(monthly_df["月份标签"]))
        sel_m = st.selectbox("选择复盘月份", options=m_list, index=0)
        mdf = monthly_df[monthly_df["月份标签"] == sel_m].sort_values("roi", ascending=False)
        fig_m = px.bar(mdf, x="渠道名称", y="roi", color=mdf["roi"].apply(lambda x: "盈利 (ROI≥1)" if x >= 1 else "亏损 (ROI<1)"), color_discrete_map={"盈利 (ROI≥1)": "#059669", "亏损 (ROI<1)": "#dc2626"}, text=mdf["roi"].apply(lambda x: f"{x:.2f}"), title=f"【{sel_m}】各渠道 ROI 排行")
        fig_m.add_hline(y=1.0, line_dash="dash", line_color="#dc2626")
        fig_m.update_traces(textposition="outside")
        fig_m.update_layout(height=380, legend_title="")
        st.plotly_chart(fig_m, use_container_width=True)
    else:
        tm_agg = team_monthly_df.groupby("月份标签", as_index=False).agg(线索量=("线索量", "sum"), 总转化量=("总转化量", "sum"), 总成本=("总成本", "sum"), 总销售额=("总销售额", "sum"), 退单=("正式课退单", "sum"))
        tm_agg["转化率"] = tm_agg["总转化量"] / tm_agg["线索量"]
        tm_agg["ROI"] = tm_agg["总销售额"] / tm_agg["总成本"]
        tm_agg["退单率"] = tm_agg["退单"] / (tm_agg["退单"] + tm_agg["总转化量"])

        tc = st.columns(len(tm_agg))
        for i, row in tm_agg.iterrows():
            with tc[i]:
                st.markdown(f"<div class='kpi-card'><div class='kpi-title'>👥 {row['月份标签']}</div><div class='kpi-val' style='color:#1e3a8a;'>ROI {row['ROI']:.2f}</div><div class='kpi-sub'>转化率 <b>{row['转化率']:.2%}</b> ｜ 退单率 {row['退单率']:.2%} ｜ 销售额 ¥{row['总销售额']:,.0f}</div></div>", unsafe_allow_html=True)

        pk_chs = st.multiselect("选择 PK 渠道", options=list(dict.fromkeys(team_monthly_df["渠道名称"])), default=list(dict.fromkeys(team_monthly_df["渠道名称"]))[:4])
        if pk_chs:
            pk_sub = team_monthly_df[team_monthly_df["渠道名称"].isin(pk_chs)]
            fig_pk = px.bar(pk_sub, x="渠道名称", y="roi", color="月份标签", barmode="group", text=pk_sub["roi"].apply(lambda x: f"{x:.2f}"), title="三大运营团队核心渠道 ROI 横向 PK", color_discrete_sequence=["#1e3a8a", "#0ea5e9", "#10b981"])
            fig_pk.add_hline(y=1.0, line_dash="dash", line_color="#dc2626")
            fig_pk.update_traces(textposition="outside")
            fig_pk.update_layout(height=380, legend_title="")
            st.plotly_chart(fig_pk, use_container_width=True)

# =============================================================================
# TAB 4: 详细数据与 Excel 导出（收纳明细，不再污染首屏）
# =============================================================================
with tab_detail:
    st.markdown(f"### 📋 【{selected_period}】渠道经营明细与口径说明")
    st.caption("统计口径：正式课退单率 = 正式课退单 / (正式课退单 + 总成交单数)；直播占比 + 私聊占比 = 100%。")
    disp = p_curr[["渠道名称", "决策象限", "线索量", "总转化率", "总转化量", "roi", "总销售额", "总成本", "总盈亏", "单粉成本", "正式课退单", "正式课总退单率", "直播占比", "私聊占比"]].copy()
    for c in ["总转化率", "正式课总退单率", "直播占比", "私聊占比"]:
        disp[c] = disp[c] * 100.0
    disp = disp.sort_values("roi", ascending=False)

    st.dataframe(disp, hide_index=True, use_container_width=True, column_config={
        "总转化率": st.column_config.NumberColumn("转化率", format="%.2f%%"),
        "roi": st.column_config.NumberColumn("ROI", format="%.2f"),
        "总销售额": st.column_config.NumberColumn("销售额", format="¥%.0f"),
        "总成本": st.column_config.NumberColumn("成本", format="¥%.0f"),
        "总盈亏": st.column_config.NumberColumn("净盈亏", format="¥%.0f"),
        "单粉成本": st.column_config.NumberColumn("CAC", format="¥%.1f"),
        "正式课总退单率": st.column_config.NumberColumn("退单率", format="%.2f%%"),
        "直播占比": st.column_config.NumberColumn("直播占比", format="%.1f%%"),
        "私聊占比": st.column_config.NumberColumn("私聊占比", format="%.1f%%"),
    })

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        disp.to_excel(writer, index=False, sheet_name=format_period_axis_label(selected_period)[:30])
    st.download_button(
        label=f"📥 导出【{selected_period}】经营明细 Excel (.xlsx)",
        data=buf.getvalue(),
        file_name=f"{selected_project}_{format_period_axis_label(selected_period)}_渠道经营明细.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary"
    )
