# ok-ap 管理插件（ok-ap-manage）

- 仓库根目录：本目录（.git 已上移）
- 版本 ZIP：`zips/okap-manage-<version>.zip`（已加入 .gitignore）
- 版本记录：`CHANGELOG.md`

## 一键打包
```
python main.py
```
会读取 manifest.json 的版本，生成 `zips/okap-manage-<version>.zip`。

## 安装

1. ok-ap →「插件」→「从 ZIP 添加」；
2. 选择 `zips/` 里对应版本；
3. 重启 ok-ap（插件不热加载）。

## 已包含的任务

- 每日串行（日常 → 耕作小屋补种 → 磨坊 → 订单 → 巡游 → 路线）
- 补充耕作小屋种子
- 巡游子路线重跑
- 分段巡游（S 级）
- S 级错误重跑

## 版本历史

见 `CHANGELOG.md`，或：

```powershell
git log --oneline --decorate
git tag
```

