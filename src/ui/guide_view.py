"""Built-in User Guide, FAQ, and Changelog view."""
from __future__ import annotations

from PySide6.QtWidgets import QTextBrowser, QVBoxLayout, QWidget

from src import __version__
from src.core.paths import get_user_data_dir


class GuideView(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)

        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        browser.setStyleSheet(
            "QTextBrowser { background-color: #131824; border: 1px solid #263044; border-radius: 10px; padding: 18px; color: #E2E8F0; }"
        )
        data_dir = str(get_user_data_dir())
        html = f"""
        <style>
            h1 {{ color: #22D3EE; font-size: 22px; margin-bottom: 6px; }}
            h2 {{ color: #F59E0B; font-size: 16px; margin-top: 20px; border-bottom: 1px solid #263044; padding-bottom: 4px; }}
            h3 {{ color: #34D399; font-size: 14px; margin-top: 14px; }}
            p, li {{ line-height: 1.65; color: #CBD5E1; font-size: 13px; }}
            code {{ background-color: #1E2536; color: #67E8F9; padding: 2px 6px; border-radius: 4px; font-family: Consolas, monospace; }}
            .box {{ background-color: #171C29; border: 1px solid #263044; border-left: 4px solid #22D3EE; padding: 10px 14px; margin: 10px 0; border-radius: 6px; }}
            .warn {{ background-color: #292012; border: 1px solid #F59E0B66; border-left: 4px solid #F59E0B; padding: 10px 14px; margin: 10px 0; border-radius: 6px; }}
        </style>

        <h1>Idle Obelisk Miner 综合计算器 — 使用说明 (v{__version__})</h1>
        <p>本软件整合了 Google Drive 中 <b>Idle Obelisk Miner (IOM)</b> 社区常用计算表格，提供统一 JSON 导入、跨模块共享属性、自由假设模拟与中英双语对照体验。</p>

        <h2>一、第一步：如何从游戏导出 JSON？</h2>
        <div class="box">
            <b>方法 A（推荐）：</b>打开游戏内菜单 → 点击 <code>Stats</code>（统计）→ 滚动到最底部 → 点击 <b>Export Stats to JSON</b> 按钮，游戏会自动把 JSON 复制到剪贴板。<br/>
            <b>方法 B（兑换码）：</b>打开游戏 <code>Options</code>（设置）→ 在兑换码输入框输入 <code>EXPORTSTATS</code> 并提交即可复制。
        </div>
        <div class="warn">
            <b>导出小贴士：</b>尽量切换到<b>没有负面词条的楼层</b>（如第 1 层），并确保你日常使用的无人机（如虚空无人机、寻脉无人机）处于装备且供油状态后再导出，这样计算结果最准确。
        </div>

        <h2>二、导入与“双层模拟”怎么玩？</h2>
        <ol>
            <li>进入左侧 <b>存档与属性中心</b>，点击 <b>从剪贴板一键粘贴并导入</b>。</li>
            <li>所有模块会自动读取这份 JSON 作为<b>真实基准层</b>，无需像原表格那样每张表重复粘贴。</li>
            <li>在任意计算器模块中，你都可以直接修改任意数值进行<b>假设模拟（What-If）</b>：
                <ul>
                    <li>被修改过的输入框会变成<b>琥珀色高亮</b>，并显示相对 JSON 基准的增减量；</li>
                    <li>结果区会实时展示模拟后的收益变化百分比（如 <code>+24.5%</code>）；</li>
                    <li>点击输入框旁的 <code>↺</code> 可单独还原该项，或点击模块右上角一键还原为 JSON 原始值。</li>
                </ul>
            </li>
            <li>顶栏支持随时切换或新建<b>多套模拟方案快照</b>，方便对比不同养成路线。</li>
        </ol>

        <h2>三、汉化与英文原版对照功能</h2>
        <ul>
            <li><b>默认模式（纯中文 · 悬停看英文）</b>：界面保持清爽纯中文，鼠标停留在任意矿石、矿脉、道具、技能或属性名上，会自动弹出气泡显示游戏里的<b>英文原名</b>与 JSON 字段名。</li>
            <li><b>括号展开模式（中英对照）</b>：点击顶栏语言切换按钮选择 <code>中英对照（括号展开）</code>，即可直接在中文旁以括号列出英文原名（如 <code>锡矿 (Tin)</code>）。</li>
            <li><b>分类细控</b>：点击顶栏 <code>原名分类 ▾</code>，可单独勾选哪些类别展开英文括号（矿石 / 矿脉 / 道具 / 无人机炸弹 / 属性指标），玩游戏对照查找最省心。</li>
        </ul>

        <h2>四、v{__version__} 已上线模块说明</h2>
        <h3>1. 宝石综合计算器 2.2（Ultimate Gem Calculator）</h3>
        <ul>
            <li><b>综合收益 &amp; 创始人模拟</b>：汇总炸弹循环、免费礼包、暴涨暴击、战利品虫、道具箱磁铁与无人机燃料净收益，并支持模拟升级更高创始人等级（F2P ~ Tier 13）的收益增幅与上线提醒周期。</li>
            <li><b>可视化炸弹循环编辑器</b>：内置 4 套经典循环预设，支持点击按钮自由增删 💎/🍒/🔋/🎲/⛲ 步骤，实时演算出每小时宝石与电池扩容收益。</li>
            <li><b>礼物期望计算</b>：精确还原 12 个基础槽 + 22 条高优覆盖链、贴纸加成与 3x/50x 全局暴击倍率。</li>
            <li><b>神圣宝箱重随 &amp; Rodys Relic DLC</b>：基于二项分布精确计算下一档神圣宝箱重随成功率与推荐结论（值得重随 / 可搏一搏 / 暂不建议），并计算距离满级 123 神圣的预计天数。</li>
        </ul>
        <h3>2. 最优刷层计算器（Best Floor To Farm V3.4.6）</h3>
        <ul>
            <li><b>最优矿石 (Best Ore)</b>：支持全 86 种矿石，综合考虑楼层词条（黄金层降率、彩虹/黄金矿衰减、游戏降速、0.4x 虚空层）、虚空传送门收益、世界 3 钓鱼公告加速与世界 4 任务速度惩罚，给出 Top 楼层排名与效率对比。</li>
            <li><b>智能辅助判断</b>：自动判断是否应启用虚空无人机、对比 <code>丰饶炸弹 (Bomb of Plenty)</code> 与 <code>嬗变炸弹 (Transmuter Bomb)</code> 收益、并检测你的炸弹是否能 100% 秒杀目标矿石及前 5 推荐层。</li>
            <li><b>最优矿脉 (Best Veins)</b>：支持全 21 种矿脉，含矿脉转化炸弹（Veinmorpher）模拟与每小时预估矿脉产出。</li>
        </ul>
        <h3>2. 青蛙与蛙卵掉落（Public Frogspawn Calculator）</h3>
        <ul>
            <li>自动读取 JSON 中的战利品蛙全套倍率与概率（并可手调宝石倍率 <code>Lootfrog Gem Multi</code>），精确计算单只青蛙、单次生成、单颗蛙卵对 10 类奖励的期望掉落，完整还原灯笼/蛙卵/蛙酸奶的稀有度上限截断规则。</li>
        </ul>
        <h3>3. 世界 3 进度清单（World 3 Checklist）</h3>
        <ul>
            <li>完整汉化世界 3 主线路线、支线属性门槛、世界 4 备战项、炼狱宠物技巧与炼狱无人机清单；支持搜索筛选、自动保存勾选，并可一键根据 JSON 自动勾选已达成的方尖碑/黑洞里程碑。</li>
        </ul>

        <h2>五、数据存储与后续扩展</h2>
        <ul>
            <li>所有存档、模拟方案与勾选进度均自动保存在本地：<code>{data_dir}</code>（默认便携存放在软件同目录，方便随 U 盘或云盘带走）。</li>
            <li>可在左侧 <b>模块管理器</b> 中自由开关或排序各个模块。后续版本（v0.2 宝石综合计算器 2.2 → v0.3 星辰清单与契约伤害 → v0.4 钓鱼模拟）将持续迭代并推送至 GitHub 仓库。</li>
        </ul>
        """
        browser.setHtml(html)
        lay.addWidget(browser)
