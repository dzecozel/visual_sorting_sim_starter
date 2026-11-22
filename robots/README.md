# 自定义机械臂模型存放目录

请将你选用的机械臂 + 夹爪模型（URDF + meshes 或 USD 文件）按子目录存放在此处，例如：

```text
robots/
└── my_arm/
    ├── my_arm_with_gripper.urdf
    └── meshes/
        ├── link1.stl
        └── ...
```

然后在 `configs/my_robot.yaml` 中将 `robot.asset_path` 指向该 URDF/USD 文件即可。
