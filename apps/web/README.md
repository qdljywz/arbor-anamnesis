# Patient Web UI

患者侧界面由编排服务托管：

```bash
uvicorn services.orchestrator.app:app --reload --port 8080
```

打开 http://127.0.0.1:8080

静态资源与模板位于 `services/orchestrator/templates` 与 `services/orchestrator/static`。