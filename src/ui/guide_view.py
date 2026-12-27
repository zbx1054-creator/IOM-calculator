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

        <h2>二、真实模式 vs 模拟模式（防误改 · 永久保存）</h2>
        <ol>
            <li>进入左侧 <b>存档与属性中心</b>，点击 <b>从剪贴板一键粘贴并导入</b>，并在下方勾选你已购买的 <b>账号永久内购包</b>（如创始人等级、多彩效力礼盒、钓鱼礼包等，勾选一次全模块共享且永久保存）。</li>
            <li><b>📌 真实模式（默认）</b>：
                <ul>
                    <li>所有由 JSON 自动读取的属性自动锁定防误改；</li>
                    <li>凡带有紫色 <code>手动</code> 标签的非 JSON 项，填好后自动<b>永久保存</b>为你的真实数据，后续重导新版 JSON 也不会被清空；</li>
                    <li>满级项目统一以翠绿 <code>✓ 当前/满级</code> 标记，未满级项目统一以琥珀黄 <code>当前/满级</code> 提醒。</li>
                </ul>
            </li>
            <li><b>🧪 模拟模式（顶栏一键切换）</b>：
                <ul>
                    <li>点击顶栏 <b>真实模式 · 点此切模拟</b> 后解锁全部字段，改动项高亮琥珀色并实时展示增减百分比；</li>
                    <li>切回真实模式或关闭软件前会自动弹窗询问：<b>保存模拟方案</b> 或 <b>不保存，还原回真实数据</b>，完全不污染真实存档。</li>
                </ul>
            </li>
        </ol>

        <h2>三、汉化与英文原版对照功能</h2>
        <ul>
            <li><b>默认模式（纯中文 · 悬停看英文）</b>：界面保持清爽纯中文，鼠标停留在任意矿石、矿脉、道具、技能或属性名上，会自动弹出气泡显示游戏里的<b>英文原名</b>与 JSON 字段名。</li>
            <li><b>括号展开模式（中英对照）</b>：点击顶栏语言切换按钮选择 <code>中英对照（括号展开）</code>，即可直接在中文旁以括号列出英文原名（如 <code>锡矿 (Tin)</code>）。</li>
            <li><b>分类细控</b>：点击顶栏 <code>原名分类 ▾</code>，可单独勾选哪些类别展开英文括号（矿石 / 矿脉 / 道具 / 无人机炸弹 / 属性指标），玩游戏对照查找最省心。</li>
        </ul>

        <h2>四、v{__version__} 已上线模块说明</h2>
        <h3>0. 全阶段进程攻略（OB0–OB74，随时可改）</h3>
        <ul>
            <li><b>读前须知与 QQ 交流群</b>：顶端固定展示读前须知与精修玩家交流 QQ 群二维码（<code>1046893941</code>），支持一键复制群号及点击放大扫码。</li>
            <li><b>智能目录与存档联动</b>：左侧自动提取全 12 个阶段目录；导入 JSON 后自动高亮你当前 Obelisk 等级所属阶段，一键直达对应攻略。</li>
            <li><b>零门槛热更新修改</b>：发现过期或勘误内容时，既可直接在软件内点 <b>编辑攻略</b> 实时分屏预览保存，也可点击 <b>外部打开 .md</b> 编辑便携文件 <code>iom_calc_data/strategy_guide.md</code> 后点 <b>刷新重载</b>，无需重新打包软件。</li>
        </ul>
        <h3>1. 宝石综合计算器 2.2（Ultimate Gem Calculator）</h3>
        <ul>
            <li><b>综合收益 &amp; 创始人模拟</b>：汇总炸弹循环、免费礼包、暴涨暴击、战利品虫、道具箱磁铁与无人机燃料净收益，并支持模拟升级更高创始人等级（F2P ~ Tier 13）的收益增幅与上线提醒周期。</li>
            <li><b>可视化炸弹循环编辑器</b>：内置 4 套经典循环预设，支持点击按钮自由增删 💎/🍒/🔋/🎲/⛲ 步骤，实时演算出每小时宝石与电池扩容收益。</li>
            <li><b>礼物期望计算</b>：精确还原 12 个基础槽 + 22 条高优覆盖链、贴纸加成与 3x/50x 全局暴击倍率。</li>
            <li><b>神圣宝箱重随 &amp; Rodys Relic DLC</b>：基于二项分布精确计算下一档神圣宝箱重随成功率与推荐结论（值得重随 / 可搏一搏 / 暂不建议），并计算距离满级 123 神圣的预计天数。</li>
        </ul>
        <h3>2. 契约与伤害计算器 2.0（Contract / Damage Calc）</h3>
        <ul>
            <li><b>期望点数与重生判断</b>：自动读取存档契约基础点与 2x/3x/5x/10x 概率，计算平均单次契约点数、标准差与本轮运气百分位，给出是否建议重刷的结论。</li>
            <li><b>33 项契约升级与预设</b>：自动同步 <code>contracts_array</code> 当前等级，支持伤害 (D) / 矿石锭 (O) / 矿脉 (V) / 星辰 (S) / 刷图综合 (F) 一键预设，精确统计所需契约点数与预计契约数。</li>
            <li><b>镐子潜力伤害模拟</b>：反推扣除伤害契约后的裸伤，推演完成 +0 ~ +12,000（或自定义）额外契约后升满三项伤害契约的潜力镐子伤害。</li>
        </ul>
        <h3>3. 最优刷层计算器（Best Floor To Farm V3.4.6）</h3>
        <ul>
            <li><b>最优矿石 (Best Ore)</b>：支持全 86 种矿石，综合考虑楼层词条（黄金层降率、彩虹/黄金矿衰减、游戏降速、0.4x 虚空层）、虚空传送门收益、世界 3 钓鱼公告加速与世界 4 任务速度惩罚，给出 Top 楼层排名与效率对比。</li>
            <li><b>智能辅助判断</b>：自动判断是否应启用虚空无人机、对比 <code>丰饶炸弹 (Bomb of Plenty)</code> 与 <code>嬗变炸弹 (Transmuter Bomb)</code> 收益、并检测你的炸弹是否能 100% 秒杀目标矿石及前 5 推荐层。</li>
            <li><b>最优矿脉 (Best Veins)</b>：支持全 21 种矿脉，含矿脉转化炸弹（Veinmorpher）模拟与每小时预估矿脉产出。</li>
        </ul>
        <h3>4. 星辰收益与清单（Star Gain Checklist V2.0.6）</h3>
        <ul>
            <li><b>星辰与超级星辰收益</b>：自动剥离导出时激活的临时增益（星爆/灵药/杨桃/冰淇淋/宇宙糖果），支持离线/在线/极致手动模式、23 颗星辰追踪与“假如洗点 (What If?)”契约/神圣遗物收益对比。</li>
            <li><b>黑洞与卡牌耗时</b>：内置全部 23 颗星辰的卡牌/多彩碎片/地狱卡牌掉率与 Ctrl-F 满收益楼层，一键估算黑洞双星与卡牌刷取耗时。</li>
            <li><b>What's Left &amp; 180 项完整清单</b>：自动读取 139 项 JSON 进度，持久化保存 41 项手动记录（卡牌/发电机/奥术师/地狱卡），支持按方尖碑、世界、分类筛选未满级提升项。</li>
        </ul>
        <h3>5. 钓鱼模拟与规划（Let's Go Fishing V3.3.3）</h3>
        <ul>
            <li><b>Obefish 升级与宝石强化排行</b>：自动同步 <code>fishing_upgrades_array</code>、<code>fishing_enhance_array</code> 与 6 个钓鱼技能树节点，精确模拟下一级增幅、所需鱼类/宝石与预计耗时并自动给出 🏆 性价比排名。</li>
            <li><b>刷鱼、卡牌与寿司耗时</b>：覆盖全部 11 个船坞（T1/T2）共 44 种鱼类，计算捕获率、每小时产量、每份寿司产量、下阶卡牌/多彩/地狱卡预计耗时，并内置 Zenith 目标鱼寿司消耗计算器。</li>
            <li><b>传说鱼与宝石总账</b>：汇总全部 11 条传说鱼的卡牌与献祭 1/2 奖励及消耗材料，并统计镀金/献祭/宝石强化/技能树总宝石进度。</li>
        </ul>
        <h3>6. 青蛙与蛙卵掉落（Public Frogspawn Calculator）</h3>
        <ul>
            <li>自动读取 JSON 中的战利品蛙全套倍率与概率（并可手调宝石倍率 <code>Lootfrog Gem Multi</code>），精确计算单只青蛙、单次生成、单颗蛙卵对 10 类奖励的期望掉落，完整还原灯笼/蛙卵/蛙酸奶的稀有度上限截断规则。</li>
        </ul>
        <h3>7. 世界 3 进度清单（World 3 Checklist）</h3>
        <ul>
            <li>完整汉化世界 3 主线路线、支线属性门槛、世界 4 备战项、炼狱宠物技巧与炼狱无人机清单；支持搜索筛选、自动保存勾选，并可一键根据 JSON 自动勾选已达成的方尖碑/黑洞里程碑。</li>
        </ul>

        <h2>五、数据存储与后续扩展</h2>
        <ul>
            <li>所有存档、模拟方案与勾选进度均自动保存在本地：<code>{data_dir}</code>（默认便携存放在软件同目录，方便随 U 盘或云盘带走）。</li>
            <li>可在左侧 <b>模块管理器</b> 中自由开关或排序全部 7 大计算器模块；后续游戏版本更新时，只需更新 <code>data/</code> 配置或新增插件模块即可轻松维护。</li>
        </ul>
        """
        browser.setHtml(html)
        lay.addWidget(browser)
