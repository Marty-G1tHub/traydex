# 参与

测试用标准库 `unittest`，不需要再装测试框架。

在项目目录执行：

```
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

没有虚拟环境时，用本机已经安装的 Python 3 执行同一条 `python -m unittest discover -s tests -v`。

本机真实注册表对照默认不跑。需要时在同一条命令前设置 `TRAYDEX_LIVE_REGISTRY=1`。GitHub Actions 的 `windows-latest` 只跑离线测试。

不要把依赖装进系统 Python，也不要另装一份 Python。缺的开发依赖先看虚拟环境里有没有，再用项目自己的 `.venv` 或 `uv` 安装。
