# RideFit AI 微信小程序

这是 RideFit AI 的微信小程序第一版，目标是课堂/真机演示：

- 填写骑行问卷
- 连接公网 HTTPS 后端
- 拉取后端样例视频列表
- 调用样例视频分析接口
- 展示评分、姿态指标和建议
- 调用综合报告接口生成报告

第一版不包含本地视频上传、图片上传、车身标点和前后对比。这些功能仍保留在 Web 版。

## 打开方式

1. 打开微信开发者工具。
2. 选择“导入项目”。
3. 项目目录选择：

```text
E:\machinelearnhomework\miniprogram
```

4. AppID 可以先使用测试号或你自己的小程序 AppID。

## 真机访问后端

微信真机不能直接访问 `localhost`，也不能访问普通 HTTP。本项目真机版需要一个公网 HTTPS 后端，例如：

```text
https://your-ridefit-api.example.com
```

后端需要暴露现有 FastAPI 接口：

- `GET /health`
- `GET /api/samples`
- `POST /api/analyze/sample?filename=...&context=...`
- `POST /api/report`

在小程序页面顶部“后端地址”输入 HTTPS 后端根地址，不要带尾部 `/`，例如：

```text
https://ridefit-api.onrender.com
```

保存后点击“重试”，状态显示“API 在线”即可分析样例。

## 微信后台配置

真机调试/发布前，需要在微信公众平台配置合法域名：

```text
开发管理 -> 开发设置 -> 服务器域名 -> request 合法域名
```

添加你的 HTTPS 后端域名，例如：

```text
https://ridefit-api.onrender.com
```

开发阶段如果使用开发者工具临时调试，可以勾选“不校验合法域名、web-view、TLS 版本以及 HTTPS 证书”，但真机体验和发布必须配置合法 HTTPS 域名。

## 后端部署提醒

当前后端分析样例视频会运行 OpenCV/MediaPipe，接口可能需要数秒到十几秒。部署平台需要：

- 支持 Python 3.11
- 能安装 `backend/requirements.txt`
- 能访问 `samples` 目录里的样例视频
- 请求超时足够长，建议至少 180 秒

小程序端已经把样例分析和报告生成请求超时设为 180 秒。
