# IOM-Calculator — Idle Obelisk Miner 综合计算器

基于 *Idle Obelisk Miner* 社区多张核心计算表格归整重构的 Windows 桌面综合计算器软件（Python + PySide6 + PyInstaller 单文件绿色版）。

## 核心特性

- **统一 JSON 存档中心**：一次粘贴/导入游戏导出的 `EXPORTSTATS` JSON，所有计算器模块共享基准属性，无需重复填表。
- **双层模拟覆盖 + 方案快照**：任意模块内可直接调整数值做假设模拟（琥珀色高亮 + 实时相对 JSON 差值），支持单字段/单模块/全局一键还原，以及多套模拟方案快照切换；重新导入新存档时自动保留手动勾选清单。
- **汉化 + 英文原名对照**：
  - 默认纯中文界面，鼠标悬停在任意矿石、矿脉、道具、技能、属性名上自动气泡显示游戏英文原名与 JSON 字段；
  - 顶栏一键切换 `纯中文（悬停看英文）` / `中英对照（括号展开）` / `纯英文原版`，并可按类别细控是否展开英文括号。
- **插件化模块架构**：数据常量与词典抽离至 `data/`，每个计算器模块独立目录（`src/modules/<id>/`），软件内提供**模块管理器**可自由显示/隐藏与排序，便于后续随表格更新持续扩展。
- **单文件绿色便携**：一键打包为独立 `IOM-Calculator.exe`，配置与进度自动保存在软件同目录 `iom_calc_data/`。

## 版本规划与进度

- [x] **v0.1.0**：核心框架 + 统一 JSON 导入与方案快照 + 双语悬停/展开系统 + 模块管理器 + 使用说明 + **最优刷层 (Best Ore / Best Veins)** + **青蛙与蛙卵掉落 (Frogspawn)** + **世界 3 进度清单**
- [x] **v0.2.0**：**宝石综合计算器 2.2**（每小时宝石/遗物/电池扩容综合收益、创始人等级模拟、可视化炸弹循环编辑器、礼物掉落期望、神圣宝箱重随概率与 Rodys Relic DLC）
- [ ] **v0.3.0**：星辰收益清单 V2.0.6 + 契约与伤害计算器 2.0
- [ ] **v0.4.0**：钓鱼模拟 V3.3.3（Obefish / 刷鱼与卡牌 / 传说鱼献祭）

## 开发与打包

```powershell
# 运行全部公式验算单元测试
python -m unittest discover -s tests -v

# 开发模式启动
python -m src.main

# 一键测试并打包单文件 dist/IOM-Calculator.exe
powershell -ExecutionPolicy Bypass -File scripts/build_exe.ps1
```
