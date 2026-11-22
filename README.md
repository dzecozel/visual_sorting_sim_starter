# 双臂协同分拣搬运赛「视觉分拣线」官方标准仿真场景（Starter Kit）

本仓库仅提供与比赛规则 1:1 对齐的**标准仿真场地、标准道具资产、通用双臂挂载接口与自动裁判评测模块**，**不包含任何视觉识别、抓取检测、逆解或轨迹规划算法方案**。各参赛队伍可自由选择合规的 7 轴机械臂、夹爪与自研算法接入本场景进行开发与自测。

## 目录结构

- `configs/arena_layout.json`：标准 1200×600 mm 台面与四区尺寸配置（**请勿修改**）
- `configs/parts_catalog.json`：18 件标准小件积木尺寸与材质配置（**请勿修改**）
- `configs/robot_config.example.yaml`：自定义机械臂、夹爪与双腕相机挂载配置模板
- `assets/`：标准积木 STL 网格与盒底分类贴图（颜色模式 / 形状模式）
- `arena/`：标准仿真环境（`SortingArenaEnv`）、挂载校验（`robot_mount.py`）与自动裁判（`ArenaReferee`）
- `scripts/generate_standard_assets.py`：标准得宝大颗粒积木 STL 网格与 1:1 毫米比例盒底贴图生成脚本
- `scripts/preview_arena.py`：空场预览脚本（无需机械臂模型即可运行）
- `scripts/check_robot_mount.py`：机械臂合规性与双腕相机视野自检脚本
- `examples/template_controller.py`：极简接入空壳代码模板
- `robots/`：存放参赛队自选机械臂与夹爪的 URDF / USD 文件

## 快速验证（空场预览）

```bash
# 初赛场景（颜色分类工单，无障碍物）
python scripts/preview_arena.py --mode color --stage prelim

# 决赛场景（形状分类工单，含随机泡沫柱障碍物）
python scripts/preview_arena.py --mode shape --stage final
```

## 接入自定义机械臂

1. 将机械臂 + 夹爪的 URDF 或 USD 文件放入 `robots/<your_robot>/`。
2. 复制 `configs/robot_config.example.yaml` 为 `configs/my_robot.yaml` 并修改关节名、初始姿态与腕部相机偏置。
3. 运行挂载校验：
   ```bash
   python scripts/check_robot_mount.py --robot configs/my_robot.yaml
   ```
4. 参考 `examples/template_controller.py` 接入你的视觉与控制代码。
