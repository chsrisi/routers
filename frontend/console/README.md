# Routers console

Vue 3 + Naive UI + Pinia + Leaflet, structured as order-checker's console
(`../../docs/CODE_RULES.md` §2.1). Served at `/` by the `frontend/web` image.

```bash
npm ci
RT_BACKEND=http://127.0.0.1:8000 npm run dev    # http://localhost:5173, /api proxied to a local backend
npm run lint && npm run check:api && npm run typecheck && npm test && npm run build
npm run gen:api                                  # after backend/openapi/admin.json changed
```
