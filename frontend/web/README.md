# Routers console image

nginx serving the built console (`../console`, a named build context) at `/` and proxying `/api`
(HTTP and the console's WebSocket) to the backend, as order-checker's `frontend/admin`. Built by
`backend/compose.yaml` (service `console`); by hand:

```bash
docker build --build-context console=../console -t routers-console .
```

`backend/tests/test_nginx_proxy.py` checks the template against the console's calls and pages.
