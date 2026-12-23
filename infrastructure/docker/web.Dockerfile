# syntax=docker/dockerfile:1.7
FROM node:22-slim AS deps
WORKDIR /repo
COPY package.json package-lock.json ./
COPY apps/web/package.json apps/web/
COPY packages/shared-contracts/package.json packages/shared-contracts/
RUN npm ci --workspace web --include-workspace-root

FROM deps AS build
COPY apps/web apps/web
COPY packages/shared-contracts packages/shared-contracts
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build -w web

FROM node:22-slim AS runtime
WORKDIR /repo
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1
COPY --from=build /repo /repo
USER node
EXPOSE 3000
CMD ["npm", "run", "start", "-w", "web"]
