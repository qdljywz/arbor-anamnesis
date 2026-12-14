# Security Policy

报告软件漏洞（注入、路径穿越、密钥泄漏、不安全默认配置等）时，请使用托管平台的 **Security Advisory / 私密安全报告**，不要在公开 Issue 里贴真实患者数据或密钥。

运行与部署相关的范围说明见 [`docs/PUBLIC_CLAIMS.md`](docs/PUBLIC_CLAIMS.md)。

## Secrets

勿提交 `.env`、API Key 或院内凭证。推理相关环境变量完整列表见 [`docs/INSTALL.md`](docs/INSTALL.md)（`AA_LLM_BASE_URL`、`AA_LLM_API_KEY`、`AA_LLM_MODEL` 等）。
